from fastapi.testclient import TestClient

from backend.admin import COOKIE
from backend.main import create_app
from backend.tests.admin_client import sign_in


def test_admin_boundary():
    with TestClient(create_app(), follow_redirects=False) as client:
        assert client.get("/products/1/similar").status_code == 200
        assert client.get("/health").status_code == 200
        for page in ("customer-segmentation", "churn-prediction", "sales-forecasting"):
            for suffix in ("", ".html"):
                response = client.get("/" + page + suffix)
                assert response.status_code == 303
                assert response.headers["location"].startswith("/admin/login?")
        for path in ("/customers", "/segments/summary", "/churn/summary",
                     "/forecast/summary", "/openapi.json", "/health?include_churn=true",
                     "/health?include_forecast=true", "/health?include_segmentation=true"):
            assert client.get(path).status_code == 401
        for path in ("/forecast", "/churn/predict", "/segments/refresh", "/churn/refresh"):
            assert client.post(path, json={}).status_code == 401
        assert client.post("/admin/login", json={"username":"wrong","password":"wrong"}).status_code == 401
        assert not client.get("/admin/session").json()["authenticated"]
        response = sign_in(client)
        assert "httponly" in response.headers["set-cookie"].lower()
        token = client.cookies[COOKIE]
        assert client.get("/customer-segmentation").status_code == 200
        assert client.get("/segments/summary").headers["cache-control"] == "no-store"
        assert client.post("/admin/logout", headers={"origin":"https://other.example"}).status_code == 403
        assert client.post("/admin/logout").status_code == 303
        assert token not in client.app.state.sessions
        assert client.get("/customers").status_code == 401
        sign_in(client)
        client.app.state.sessions[client.cookies[COOKIE]] = 0
        assert client.get("/customers").status_code == 401
