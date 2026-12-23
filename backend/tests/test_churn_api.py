import json
import shutil

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.churn_config import FEATURES, MODELS
from backend.tests.admin_client import sign_in
from backend.main import create_app
from backend.services.churn_model import build, load, predict, risk, tensorflow
from backend.services.churn_prediction import ChurnService


@pytest.fixture(scope="module")
def client():
    with TestClient(create_app()) as c:
        sign_in(c)
        yield c


def test_build_and_restore(tmp_path):
    assert build().input_shape == (None, len(FEATURES))
    model, params, report = load(MODELS)
    path = tmp_path / "roundtrip.keras"
    model.save(path)
    restored = tensorflow().keras.models.load_model(path, compile=False)
    x = np.zeros((3, len(FEATURES)), dtype="float32")
    p = predict(model, x)
    assert ((p >= 0) & (p <= 1)).all()
    np.testing.assert_allclose(p, predict(restored, x), atol=1e-6)
    assert list(params["names"]) == list(FEATURES)


@pytest.mark.parametrize(
    "p,name",
    [
        (0, "Low Risk"),
        (0.29999, "Low Risk"),
        (0.3, "Medium Risk"),
        (0.6, "High Risk"),
        (0.8, "Very High Risk"),
        (1, "Very High Risk"),
    ],
)
def test_bands(p, name):
    assert risk(p) == name


def test_summary(client):
    s = client.get("/churn/summary").json()
    a = client.get("/churn/analytics").json()
    assert (
        sum(s["risk_distribution"].values())
        == len(a["points"])
        == s["eligible_customers"]
    )
    assert s["expected_churn_count"] == pytest.approx(
        sum(r["churn_probability"] for r in a["points"])
    )
    assert client.get("/health?include_churn=true").json()["churn"]["model_loaded"]
    assert client.get("/churn/model-metrics").json()["roc_auc"] > 0
    assert len(client.get("/churn/feature-importance").json()["features"]) == len(
        FEATURES
    )
    assert client.post("/churn/refresh").status_code == 403


def test_live_simulator(client):
    rows = client.get("/churn/customers?page_size=3&min_probability=0.3").json()[
        "customers"
    ]
    ids = [r["customer_id"] for r in rows]
    assert (
        client.post("/churn/predict-batch", json={"customer_ids": ids}).json()[
            "predictions"
        ]
        == rows
    )
    for row in rows:
        key = row["customer_id"]
        c = client.post("/churn/predict", json={"customer_id": key}).json()
        assert len(c["sensitivity"]) == len(FEATURES)
        assert c["churn_probability"] == pytest.approx(
            row["churn_probability"], abs=1e-6
        )
        f = {k: c["customer_features"][k] for k in FEATURES}
        r = client.post("/churn/predict", json={"features": f})
        assert r.json()["churn_probability"] == pytest.approx(c["churn_probability"])
        assert client.get("/churn/retention/" + key).json()["retention_recommendations"]
        for bad in [
            dict(total_orders=0),
            dict(customer_tenure_days=-1),
            dict(orders_last_90_days=0),
            dict(email="x"),
            dict(days_since_last_order=60),
        ]:
            assert (
                client.post(
                    "/churn/predict", json={"features": {**f, **bad}}
                ).status_code
                == 422
            )


@pytest.mark.parametrize("status", ["Already Inactive", "No Purchase History"])
def test_exclusions(client, status):
    key = client.get("/churn/customers", params={"status": status}).json()["customers"][
        0
    ]["customer_id"]
    c = client.get("/churn/customer/" + key).json()
    assert c["risk_category"] is c["churn_probability"] is None


def test_invalid(client):
    raw = '{"features":{"refund_ratio":NaN}}'
    assert (
        client.post(
            "/churn/predict", content=raw, headers={"Content-Type": "application/json"}
        ).status_code
        == 422
    )
    assert (
        client.get("/health?include_segmentation=true&include_churn=true").json()[
            "churn"
        ]["status"]
        == "ready"
    )
    assert client.get("/churn/customer/CUST9999").status_code == 404
    assert client.get("/churn/customers?min_probability=2").status_code == 422
    assert client.post("/churn/predict", json={"features": {}}).status_code == 422
    assert (
        client.post(
            "/churn/predict-batch", json={"customer_ids": ["CUST0001"] * 201}
        ).status_code
        == 422
    )


def test_missing_artifacts(tmp_path):
    with TestClient(create_app()) as c:
        sign_in(c)
        c.app.state.churn = ChurnService(tmp_path)
        assert c.get("/churn/summary").status_code == 503
        assert (
            c.get("/health?include_churn=true").json()["churn"]["status"]
            == "unavailable"
        )
        assert (
            c.get("/products/1/similar").status_code
            == c.get("/segments/summary").status_code
            == 200
        )
        shutil.copytree(MODELS, tmp_path, dirs_exist_ok=True)
        (tmp_path / "churn_scaler.npz").unlink()
        assert c.get("/churn/summary").status_code == 503
        file = tmp_path / "churn_metadata.json"
        file.write_text(
            json.dumps({**json.loads(file.read_text()), "model_version": "old"})
        )
        with pytest.raises(ValueError, match="version"):
            load(tmp_path)
