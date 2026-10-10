"""健康检查与注册登录冒烟测试：CI 与本地 `pytest` 都跑它。"""
import uuid

from fastapi.testclient import TestClient

from app.main import app


def test_health():
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_register_and_login():
    client = TestClient(app)
    # 每次用随机用户名，保证测试可重复运行
    username = f"smoke_{uuid.uuid4().hex[:8]}"

    resp = client.post(
        "/api/auth/register", json={"username": username, "password": "secret123"}
    )
    assert resp.status_code == 200, resp.text

    resp = client.post(
        "/api/auth/login", data={"username": username, "password": "secret123"}
    )
    assert resp.status_code == 200, resp.text
    assert "access_token" in resp.json()

    # 带 token 访问 /api/users/me，验证鉴权链路
    token = resp.json()["access_token"]
    resp = client.get("/api/users/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert resp.json()["username"] == username
