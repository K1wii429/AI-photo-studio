"""健康检查冒烟测试：CI 与本地 `pytest` 都跑它。"""
from fastapi.testclient import TestClient

from app.main import app


def test_health():
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_register_and_login():
    client = TestClient(app)
    resp = client.post(
        "/api/auth/register", json={"username": "smoke_user", "password": "secret123"}
    )
    assert resp.status_code == 200
    resp = client.post(
        "/api/auth/login", data={"username": "smoke_user", "password": "secret123"}
    )
    assert resp.status_code == 200
    assert "access_token" in resp.json()
