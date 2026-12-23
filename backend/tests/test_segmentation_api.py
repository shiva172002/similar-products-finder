"""Cross-check the live FastAPI pipeline against the bundled transaction rows."""

import csv
from collections import Counter, defaultdict
from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sklearn.cluster import KMeans

from backend.config import CUSTOMERS_PATH, REFERENCE_DATE, TRANSACTIONS_PATH
from backend.tests.admin_client import sign_in
from backend.main import create_app

HEALTH = "/health?include_segmentation=true"
REFRESH = {"X-Requested-With": "XMLHttpRequest"}


@pytest.fixture(scope="module")
def client() -> Iterator[TestClient]:
    with TestClient(create_app()) as active:
        sign_in(active)
        yield active


def test_health_is_backward_compatible(client: TestClient) -> None:
    original = client.get("/health").json()
    health = client.get(HEALTH).json()
    stats = health.pop("segmentation")
    assert health == original
    assert (
        stats["customer_dataset_available"] and stats["transaction_dataset_available"]
    )
    assert stats["rfm_status"] == stats["clustering_status"] == "ready"
    assert stats["total_customers"] >= 1000 and stats["last_updated"]
    assert stats["error"] is None


def test_segments_reconcile(client: TestClient) -> None:
    summary = client.get("/segments/summary").json()
    groups = summary["segments"]
    assert summary["total_segments"] == len(groups)
    assert sum(g["customer_count"] for g in groups) == summary["classified_customers"]
    assert (
        summary["classified_customers"]
        + summary["no_purchase_history"]
        + summary["unclassified_customers"]
    ) == summary["total_customers"]
    assert sum(Decimal(str(g["total_revenue"])) for g in groups) == Decimal(
        str(summary["total_revenue"])
    )
    for field in ["customer_percentage", "revenue_percentage"]:
        assert sum(g[field] for g in groups) == pytest.approx(100)
    assert summary["average_customer_spending"] == round(
        summary["total_revenue"] / summary["total_customers"], 2
    )
    assert summary["average_order_value"] == round(
        summary["total_revenue"] / summary["qualifying_orders"], 2
    )
    assert {g["representative_id"] for g in groups} == {
        demo["customer_id"] for demo in summary["demos"]
    }


def test_rfm_against_source_csv(client: TestClient) -> None:
    # Use Decimal and sets directly on the CSV to check the entire Pandas result
    # independently, including the exclusion of fully refunded orders.
    amounts = Counter()
    order_ids = defaultdict(set)
    latest = {}
    with TRANSACTIONS_PATH.open(encoding="utf-8-sig", newline="") as file:
        for line in csv.DictReader(file):
            net = Decimal(line["total_amount"]) - Decimal(line["refund_amount"])
            if line["order_status"] == "Cancelled" or net <= 0:
                continue
            key = line["customer_id"]
            purchased = date.fromisoformat(line["order_date"])
            amounts[key] += net
            order_ids[key].add(line["order_id"])
            latest[key] = max(latest.get(key, purchased), purchased)
    chart = client.get("/segments/analytics").json()
    summary = client.get("/segments/summary").json()
    assert summary["classified_customers"] == len(amounts) == len(chart["points"])
    assert summary["qualifying_orders"] == sum(
        len(values) for values in order_ids.values()
    )
    assert Decimal(str(summary["total_revenue"])) == sum(amounts.values())
    for point in chart["points"]:
        key = point["customer_id"]
        assert point["recency"] == (REFERENCE_DATE - latest[key]).days
        assert point["frequency"] == len(order_ids[key])
        assert Decimal(str(point["monetary"])) == amounts[key]
    for buckets in chart["distributions"].values():
        assert sum(bucket["count"] for bucket in buckets) == len(amounts)


def test_model_metrics_and_demo_selection(client: TestClient) -> None:
    metrics = client.get("/segments/model-metrics").json()
    summary = client.get("/segments/summary").json()
    assert metrics["reference_date"] == REFERENCE_DATE.isoformat()
    assert metrics["last_updated"] == summary["last_updated"]
    assert metrics["selected_k"] == summary["total_segments"]
    scores = {row["k"]: row for row in metrics["elbow_results"]}
    assert sorted(scores) == list(range(2, 11))
    winner = scores[metrics["selected_k"]]
    assert winner["silhouette_score"] == metrics["silhouette_score"]
    assert winner["inertia"] == metrics["inertia"] > 0
    assert sum(metrics["cluster_sizes"]) == summary["classified_customers"]
    points = client.get("/segments/analytics").json()["points"]
    for profile in summary["segments"]:
        members = [p for p in points if p["segment_id"] == profile["segment_id"]]
        assert len(members) == profile["customer_count"]
        matrix = np.array(
            [[p["recency"], p["frequency"], p["monetary"]] for p in members]
        )
        scaling = metrics["scaling"]
        scaled = (np.log1p(matrix) - scaling["means"]) / scaling["scales"]
        assert np.allclose(profile["centroid"], scaled.mean(axis=0))
        distances = np.linalg.norm(scaled - profile["centroid"], axis=1)
        assert (
            members[np.argmin(distances)]["customer_id"] == profile["representative_id"]
        )


def test_customer_detail_and_order_history(client: TestClient) -> None:
    demos = client.get("/segments/summary").json()["demos"]
    for customer in demos:
        url = f"/customers/{customer['customer_id']}"
        person = client.get(url).json()
        assert person == client.get(url + "/segment").json()
        assert "email" not in person
        assert (
            person["explanation"]
            and person["insights"]
            and person["marketing_recommendations"]
        )
        assert person["segment_id"] == customer["segment_id"]
        scores = person["rfm_scores"]
        assert sum(map(int, scores["rfm_code"])) == scores["total_score"]
        rows = client.get(url + "/transactions?page_size=200").json()["transactions"]
        assert len({row["order_id"] for row in rows}) == person["total_orders"]
        assert all(row["customer_id"] == customer["customer_id"] for row in rows)
        orders = [row for row in rows if row["qualifying"]]
        assert len({row["order_id"] for row in orders}) == person["rfm"]["frequency"]
        assert sum(row["net_amount"] for row in orders) == pytest.approx(
            person["rfm"]["monetary"]
        )
        monthly = person["monthly_history"]
        assert sum(m["monetary"] for m in monthly) == pytest.approx(
            person["rfm"]["monetary"]
        )
        assert sum(m["frequency"] for m in monthly) == person["rfm"]["frequency"]
        if len(rows) > 1:
            second = client.get(url + "/transactions?page_size=1&page=2").json()
            assert second["total"] == len(rows) and second["transactions"] == rows[1:2]
        # Purchased product IDs are genuine references to the existing finder.
        alternatives = client.get(f"/products/{orders[0]['product_id']}/similar").json()
        assert (
            alternatives["selected_product"]["product_name"]
            == orders[0]["product_name"]
        )


def test_nonbuyers_have_no_synthetic_scores(client: TestClient) -> None:
    data = client.get("/segments/no-history/customers?page_size=200").json()
    assert (
        data["total"]
        == client.get("/segments/summary").json()["no_purchase_history"]
        > 0
    )
    for customer in data["customers"]:
        assert customer["segment"] == "No Purchase History"
        assert (
            customer["rfm"] is customer["rfm_scores"] is customer["cluster_id"] is None
        )
        assert customer["average_order_value"] is customer["last_purchase_date"] is None
    key = data["customers"][0]["customer_id"]
    detail = client.get(f"/customers/{key}/segment").json()
    assert all(m["monetary"] == m["frequency"] == 0 for m in detail["monthly_history"])


def test_search_filter_pagination(client: TestClient) -> None:
    segment = client.get("/segments/summary").json()["segments"][0]["segment_id"]
    url = f"/segments/{segment}/customers"
    selected = client.get(url + "?page_size=4&sort=frequency_desc").json()
    page = client.get(
        "/customers",
        params={
            "segment": segment,
            "page_size": 2,
            "page": 2,
            "sort": "frequency_desc",
        },
    ).json()
    assert page["total"] == selected["total"]
    assert page["customers"] == selected["customers"][2:]
    one = page["customers"][0]
    assert "email" not in one
    for term in [one["customer_name"], one["customer_id"]]:
        result = client.get(url, params={"search": term.lower()}).json()
        assert one in result["customers"]

    bounds = {}
    for field, key in [
        ("monetary", "spending"),
        ("frequency", "frequency"),
        ("recency", "recency"),
    ]:
        bounds["min_" + key] = bounds["max_" + key] = one["rfm"][field]
    assert one in client.get("/customers", params=bounds).json()["customers"]
    assert (
        client.get(url, params={"search": "no such person"}).json()["customers"] == []
    )


@pytest.mark.parametrize("sort", ["monetary_desc", "frequency_asc", "recency_desc"])
def test_sort_and_numeric_ranges(client: TestClient, sort: str) -> None:
    params = {
        "sort": sort,
        "min_recency": 20,
        "max_spending": 75000,
        "min_frequency": 3,
    }
    results = client.get("/customers", params=params).json()["customers"]
    numbers = [customer["rfm"] for customer in results]
    assert len(numbers) > 1
    assert all(
        n["recency"] >= 20 and n["frequency"] >= 3 and n["monetary"] <= 75000
        for n in numbers
    )
    field, direction = sort.split("_")
    values = [n[field] for n in numbers]
    assert values == sorted(values, reverse=direction == "desc")


@pytest.mark.parametrize(
    ("url", "status"),
    [
        ("/customers/not-an-id", 422),
        ("/customers/CUST999999", 404),
        ("/customers/CUST999999/segment", 404),
        ("/customers/CUST999999/transactions", 404),
        ("/customers?page_size=201", 422),
        ("/customers?sort=age", 422),
        ("/customers?max_frequency=-1", 422),
        ("/customers?min_spending=NaN", 422),
        ("/customers?min_recency=40&max_recency=20", 422),
        ("/segments/no-such-group/customers", 404),
    ],
)
def test_invalid_request(client: TestClient, url: str, status: int) -> None:
    response = client.get(url)
    assert response.status_code == status
    assert response.json()["detail"]


@pytest.mark.parametrize("missing", ["customers_path", "transactions_path"])
def test_missing_data_does_not_break_products(tmp_path: Path, missing: str) -> None:
    with TestClient(create_app(**{missing: tmp_path / "absent.csv"})) as local:
        sign_in(local)
        assert local.get("/products/1/similar").status_code == 200
        assert local.get("/customers").status_code == 503
        status = local.get(HEALTH).json()
        assert status["engine_status"] == "ready"
        assert status["segmentation"]["rfm_status"] == "unavailable"


def test_unavailable_model_and_multiline_orders(tmp_path: Path) -> None:
    people = tmp_path / "customers.csv"
    people.write_text(
        "\n".join(CUSTOMERS_PATH.read_text(encoding="utf-8").splitlines()[:2]),
        encoding="utf-8",
    )
    orders = tmp_path / "transactions.csv"
    header = TRANSACTIONS_PATH.read_text(encoding="utf-8").splitlines()[0]
    lines = [
        "ORD1,CUST0001,1,2026-11-30,1,500,50,450,0,Completed,UPI",
        "ORD1,CUST0001,2,2026-11-30,2,150,0,300,100,Partially Refunded,UPI",
        "ORD2,CUST0001,3,2026-12-01,1,400,0,400,400,Refunded,Cash",
    ]
    orders.write_text("\n".join([header, *lines]), encoding="utf-8")
    with TestClient(
        create_app(customers_path=people, transactions_path=orders)
    ) as local:
        sign_in(local)
        assert local.get("/segments/model-metrics").json()["selected_k"] == 0
        assert (
            local.get(HEALTH).json()["segmentation"]["clustering_status"]
            == "insufficient_data"
        )
        detail = local.get("/customers/CUST0001").json()
        assert detail["segment_id"] == "unclassified"
        assert detail["rfm"] == {"recency": 17, "frequency": 1, "monetary": 650}
        assert detail["monthly_history"][-2] == {
            "month": "2026-11",
            "frequency": 1,
            "monetary": 650,
        }
        assert local.get("/segments/summary").json()["unclassified_customers"] == 1
        # With only a refunded order left there should be no customer points.
        orders.write_text(header + "\n" + lines[-1], encoding="utf-8")
        summary = local.post("/segments/refresh", headers=REFRESH).json()
        assert summary["total_revenue"] == summary["qualifying_orders"] == 0
        assert summary["no_purchase_history"] == 1
        assert local.get("/segments/analytics").json()["points"] == []


def test_refresh_and_failure_isolation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    people = tmp_path / "customers.csv"
    original = CUSTOMERS_PATH.read_text(encoding="utf-8")
    people.write_text(original, encoding="utf-8")
    with TestClient(create_app(customers_path=people)) as local:
        sign_in(local)
        initial = local.get("/segments/summary").json()
        assert local.post("/segments/refresh").status_code == 403
        people.write_text(
            original.replace("@example.com", "@invalid.test", 1), encoding="utf-8"
        )
        assert local.post("/segments/refresh", headers=REFRESH).status_code == 503
        assert local.get("/segments/summary").json() == initial
        assert local.get(HEALTH).json()["segmentation"]["error"]
        people.write_text(original, encoding="utf-8")
        refreshed = local.post("/segments/refresh", headers=REFRESH).json()
        assert refreshed["last_updated"] != initial["last_updated"]
        assert refreshed["segments"] == initial["segments"]

        def cannot_fit(*args: object, **kwargs: object) -> None:
            raise RuntimeError("training should only happen on explicit refresh")

        monkeypatch.setattr(KMeans, "fit", cannot_fit)
        for url in ["/customers", "/segments/analytics", "/segments/model-metrics"]:
            assert local.get(url).status_code == 200
        assert local.post("/segments/refresh", headers=REFRESH).status_code == 503
        assert local.get("/segments/summary").json() == refreshed
        assert local.get("/products/1/compare/11").status_code == 200
