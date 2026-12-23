import os


def sign_in(client):
    password = os.getenv("FINDER_ADMIN_PASSWORD") or "admin"
    result = client.post("/admin/login", json={"username": "admin", "password": password})
    assert result.status_code == 200
    return result
