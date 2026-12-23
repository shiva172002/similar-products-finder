"""Exercise FastAPI end to end with its real startup loader and model."""

from collections.abc import Iterator
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sklearn.feature_extraction.text import TfidfVectorizer

from backend.config import DEMO_IDS, HERO_ID
from backend.tests.admin_client import sign_in
from backend.main import app, create_app


@pytest.fixture(scope="module")
def client() -> Iterator[TestClient]:
    # The context manager runs FastAPI's startup and shutdown hooks.
    with TestClient(app) as test_client:
        yield test_client


def test_health_and_docs(client: TestClient, products: pd.DataFrame) -> None:
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json() == {
        "status": "ok",
        "engine_status": "ready",
        "dataset_available": True,
        "total_products": len(products),
    }
    assert client.get("/docs").url.path == "/admin/login"
    sign_in(client)
    assert client.get("/docs").status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    assert "/products/{product_id}/similar" in paths
    client.post("/admin/logout")


def test_catalog_summary(client: TestClient, products: pd.DataFrame) -> None:
    categories = client.get("/categories").json()
    brands = client.get("/brands").json()
    assert set(categories) == set(products.category)
    assert set(brands) == set(products.brand)
    assert client.get("/stats").json() == {
        "total_products": len(products),
        "total_categories": len(categories),
        "total_brands": len(brands),
        "average_price": round(products.price.mean(), 2),
        "min_price": products.price.min(),
        "max_price": products.price.max(),
    }


def test_pagination(client: TestClient, products: pd.DataFrame) -> None:
    page = client.get("/products?page=2&page_size=11").json()
    assert page["page"] == 2 and page["page_size"] == 11
    assert page["total"] == len(products)
    assert page["pages"] == (len(products) + 10) // 11
    ids = [p["product_id"] for p in page["products"]]
    assert ids == products.product_id[11:22].tolist()


def test_product_and_filters(client: TestClient, products: pd.DataFrame) -> None:
    source = products.iloc[0]
    product = client.get(f"/products/{source.product_id}").json()
    assert product["product_name"] == source.product_name
    assert product["tags"] == source.tags.split("|")
    assert isinstance(product["specifications"], dict) and product["specifications"]
    filters = {
        "category": source.category,
        "brand": source.brand,
        "min_price": source.price,
        "max_price": source.price,
        "search": source.product_name.swapcase(),
    }
    assert client.get("/products", params=filters).json()["products"] == [product]
    empty = client.get("/products", params={"search": "nosuchproduct123"}).json()
    assert empty["total"] == 0 and empty["products"] == []


def test_combined_budget_search(client: TestClient, products: pd.DataFrame) -> None:
    expected = products[(products.category == "Laptops") & (products.price <= 60000)]
    response = client.get("/products?category=Laptops&max_price=60000&page_size=100")
    assert len(expected) > 0
    ids = {p["product_id"] for p in response.json()["products"]}
    assert ids == set(expected.product_id)


def test_brand_and_min_price(client: TestClient, products: pd.DataFrame) -> None:
    expected = products[(products.brand == "Apple") & (products.price >= 50000)]
    page = client.get("/products?brand=apple&min_price=50000&page_size=200").json()
    assert len(expected) > 0
    assert {item["product_id"] for item in page["products"]} == set(expected.product_id)


def test_search_terms_in_any_order(client: TestClient) -> None:
    result = client.get("/products", params={"search": "SMARTPHONES Samsung"}).json()
    assert result["products"]
    for item in result["products"]:
        assert item["brand"] == "Samsung" and item["category"] == "Smartphones"


@pytest.mark.parametrize(
    ("order", "field", "reverse"),
    [
        ("price_asc", "price", False),
        ("price_desc", "price", True),
        ("rating_desc", "rating", True),
        ("name_asc", "product_name", False),
    ],
)
def test_sort(client: TestClient, order: str, field: str, reverse: bool) -> None:
    result = client.get(f"/products?page_size=200&sort={order}").json()
    values = [item[field] for item in result["products"]]
    if field == "product_name":
        values = [name.casefold() for name in values]
    assert values == sorted(values, reverse=reverse)


def test_showcase(client: TestClient) -> None:
    result = client.get("/showcase").json()
    assert result["hero"]["product_id"] == HERO_ID
    assert tuple(p["product_id"] for p in result["demos"]) == DEMO_IDS


@pytest.mark.parametrize("source", DEMO_IDS)
def test_recommend_and_compare(client: TestClient, source: int) -> None:
    result = client.get(f"/products/{source}/similar").json()
    selected = result["selected_product"]
    assert selected == client.get(f"/products/{source}").json()
    assert len(result["recommendations"]) == 5
    for item in result["recommendations"]:
        assert item["reasons"] and all(item["reasons"])
        assert item["price_difference"] == item["price"] - selected["price"]
        path = f"/products/{source}/compare/{item['product_id']}"
        comparison = client.get(path).json()
        assert comparison["product_a"] == selected
        assert comparison["product_b"]["product_id"] == item["product_id"]
        assert comparison["price_difference"] == abs(item["price_difference"])
        other_tags = {tag.casefold() for tag in item["tags"]}
        common = [tag for tag in selected["tags"] if tag.casefold() in other_tags]
        assert comparison["common_tags"] == common
        assert comparison["similarity_percentage"] == item["similarity_percentage"]
        assert comparison["similarity_score"] == pytest.approx(item["similarity_score"])
        parts = comparison["contributions"]
        assert set(parts) == {"category", "text", "brand", "price"}
        assert sum(parts.values()) == pytest.approx(item["similarity_score"] * 100)


def test_model_reused(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def reject_refit(*args, **kwargs) -> None:
        pytest.fail("A product request tried to fit TF-IDF again after startup.")

    monkeypatch.setattr(TfidfVectorizer, "fit_transform", reject_refit)
    for count in [3, 10, 15, 20]:
        result = client.get(f"/products/1/similar?top_n={count}").json()
        assert len(result["recommendations"]) == count


@pytest.mark.parametrize(
    "path",
    [
        "/products/0",
        "/products/-1/similar",
        "/products/abc",
        "/products/1/compare/foo",
        "/products/1/similar?top_n=0",
        "/products/1/similar?top_n=21",
        "/products/1/similar?top_n=bad",
        "/products?page=0",
        "/products?page_size=201",
        "/products?min_price=-1",
        "/products?min_price=50&max_price=40",
        "/products?max_price=NaN",
        "/products?sort=unknown",
    ],
)
def test_invalid_input(client: TestClient, path: str) -> None:
    response = client.get(path)
    assert response.status_code == 422 and response.json()["detail"]


@pytest.mark.parametrize(
    "path",
    ["/products/999999", "/products/999999/similar", "/products/1/compare/999999"],
)
def test_missing_product(client: TestClient, path: str) -> None:
    response = client.get(path)
    assert response.status_code == 404 and response.json()["detail"]


@pytest.mark.parametrize("data", [None, "", "bad,columns\na,b\n"])
def test_unusable_catalog(tmp_path: Path, data: str | None) -> None:
    path = tmp_path / "catalog.csv"
    if data is not None:
        path.write_text(data, encoding="utf-8")
    with TestClient(create_app(data_path=path)) as client:
        response = client.get("/health")
        assert response.status_code == 503
        assert response.json()["engine_status"] == "unavailable"
        assert response.json()["total_products"] == 0
        assert client.get("/products").status_code == 503


def test_unexpected_error_is_safe(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail_lookup(product_id: int) -> None:
        raise RuntimeError("private diagnostic information")

    test_app = create_app()
    with TestClient(test_app, raise_server_exceptions=False) as client:
        monkeypatch.setattr(test_app.state.engine, "get_product", fail_lookup)
        response = client.get("/products/1")
        assert response.status_code == 500
        assert response.json()["detail"]
        assert "private diagnostic information" not in response.text
