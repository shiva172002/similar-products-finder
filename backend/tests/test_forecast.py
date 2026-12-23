"""Check leakage, chronology, model reload, reconciliation and real API responses."""

from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend.tests.admin_client import sign_in
from backend.main import create_app
from backend.routes.forecast import ForecastService
from backend.services.forecast_features import inputs, panel, periods, targets, windows
from backend.services.forecast_model import metrics


def test_no_future_or_cross_product_observations():
    values = pd.DataFrame(
        {1: np.arange(100), 2: np.arange(100) + 1000},
        index=pd.date_range("2025-01-01", periods=100),
    )
    x = inputs(values, np.ones(2))
    assert x[60, 0, :4].tolist() == [59, 53, 56, 45.5]
    assert x[60, 1, 0] == 1059
    assert windows(x, [60]).shape == (2, 28, 8)
    assert targets(values, [60])[0, 0].tolist() == list(range(60, 90))
    values.iloc[60:] = 99999
    np.testing.assert_array_equal(
        windows(x, [60]), windows(inputs(values, np.ones(2)), [60])
    )


def test_temporal_boundaries(products):
    s = panel(products)
    a, b, c = periods(len(s))
    assert a[-1] + 30 <= b[0] and b[-1] + 30 <= c[0] and c[-1] + 30 == len(s)
    with pytest.raises(ValueError):
        periods(40)


@pytest.mark.parametrize(
    "data", ["2025-01-02,1,-1", "2025-01-01,1,5", "2025-01-03,1,8", "2025-01-02,1,"]
)
def test_bad_panel(tmp_path, data):
    path = tmp_path / "sales.csv"
    path.write_text("date,product_id,quantity_sold\n2025-01-01,1,4\n" + data)
    with pytest.raises(ValueError):
        panel(pd.DataFrame({"product_id": [1]}), path)


def test_zero_policy():
    m = metrics([0, 4], [1, 2])
    assert (
        m["mape"] == 50
        and m["excluded"] == 1
        and m["rmse"] == pytest.approx(np.sqrt(2.5))
    )
    assert metrics([0], [1])["wape"] is None
    assert metrics([0], [1])["mape"] is None


@pytest.fixture(scope="module")
def api():
    with TestClient(create_app()) as c:
        sign_in(c)
        yield c


@pytest.mark.parametrize("days", [7, 14, 30])
def test_forecast(api, days):
    a = api.post("/forecast", json={"product_id": 1, "horizon_days": days}).json()
    ref = date.fromisoformat(a["forecast_reference_date"])
    assert len(a["forecast"]) == days
    for i, d in enumerate(a["forecast"], 1):
        assert d["date"] == str(ref + timedelta(days=i))
        assert d["predicted_quantity"] >= 0 and d["actual_quantity"] is None
    assert a["total_predicted_quantity"] == pytest.approx(
        sum(d["predicted_quantity"] for d in a["forecast"])
    )
    assert a["previous_quantity"] == sum(
        d["quantity_sold"] for d in a["history"][-days:]
    )
    s = api.get("/forecast/summary", params={"horizon_days": days}).json()
    cat = api.post(
        "/forecast", json={"category": a["category"], "horizon_days": days}
    ).json()
    assert cat["total_predicted_quantity"] == pytest.approx(
        sum(p["predicted"] for p in s["products"] if p["category"] == a["category"])
    )
    b = api.get(
        "/forecast/backtest",
        params={
            "category": a["category"],
            "horizon_days": days,
            "reference_date": s["backtest_dates"][0],
        },
    ).json()
    assert b["errors"]["observations"] == days
    assert b["forecast"][0]["actual_quantity"] is not None


@pytest.mark.parametrize(
    "payload,status",
    [
        ({}, 422),
        ({"product_id": 1, "category": "Shoes"}, 422),
        ({"product_id": 1, "horizon_days": 20}, 422),
        ({"product_id": True}, 422),
        ({"category": "   "}, 422),
        ({"category": "Missing"}, 404),
        ({"product_id": 99999}, 404),
    ],
)
def test_invalid(api, payload, status):
    assert (
        api.post("/forecast", json={"horizon_days": 7, **payload}).status_code == status
    )


def test_holdout(api):
    s = api.get("/forecast/summary").json()
    assert api.get("/health?include_forecast=true&include_segmentation=true").json()[
        "forecast"
    ]["model_loaded"]
    assert (
        api.get(
            "/forecast/backtest",
            params={
                "product_id": 1,
                "horizon_days": 7,
                "reference_date": s["reference_date"],
            },
        ).status_code
        == 422
    )
    snapshot = api.app.state.forecast.snapshot
    test = snapshot.predictions[:-1]
    actual = snapshot.sales.iloc[-150:].to_numpy().reshape(5, 30, -1).transpose(0, 2, 1)
    saved = api.get("/forecast/model-metrics").json()["test"]["product"]["30"]["LSTM"]
    assert metrics(actual, test)["rmse"] == pytest.approx(saved["rmse"], abs=1e-5)


def test_unavailable(tmp_path):
    with TestClient(create_app()) as c:
        sign_in(c)
        c.app.state.forecast = ForecastService(tmp_path)
        assert c.get("/forecast/summary").status_code == 503
        assert (
            c.get("/health?include_forecast=true").json()["forecast"]["status"]
            == "unavailable"
        )
        assert c.get("/products/1").status_code == 200
