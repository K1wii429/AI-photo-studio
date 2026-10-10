import io
from pathlib import Path

import jwt
import pytest
from PIL import Image

from app.core.config import settings
from app.core.database import SessionLocal
from app.models import Task, Template
from app.services.photo_tools import check_image

FACE = Path(__file__).parent / "fixtures" / "astronaut.jpg"


def account(client, name="student1"):
    assert (
        client.post(
            "/api/auth/register", json={"username": name, "password": "secret123"}
        ).status_code
        == 200
    )
    token = client.post("/api/auth/login", data={"username": name, "password": "secret123"}).json()[
        "access_token"
    ]
    return {"Authorization": f"Bearer {token}"}


def upload(client, headers, content=None, consent=True):
    return client.post(
        "/api/photos/upload",
        headers=headers,
        files={
            "file": (
                "photo.jpg",
                content if content is not None else FACE.read_bytes(),
                "image/jpeg",
            )
        },
        data={"consent": str(consent).lower()},
    )


def plain(size=(512, 512)):
    stream = io.BytesIO()
    Image.new("RGB", size, "white").save(stream, "JPEG")
    return stream.getvalue()


def test_account_and_profile(client):
    headers = account(client)
    assert client.get("/api/users/me").status_code == 401
    assert (
        client.post(
            "/api/auth/register", json={"username": "student1", "password": "secret123"}
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/auth/login", data={"username": "student1", "password": "wrong"}
        ).status_code
        == 401
    )
    result = client.put(
        "/api/users/me",
        headers=headers,
        json={"display_name": "学生一", "email": "one@example.com"},
    )
    assert result.status_code == 200 and result.json()["display_name"] == "学生一"
    assert client.get("/api/users/me", headers=headers).json()["email"] == "one@example.com"
    assert client.put("/api/users/me", headers=headers, json={"email": "bad"}).status_code == 422
    invalid = jwt.encode({"sub": "not-an-id"}, settings.SECRET_KEY, algorithm="HS256")
    assert (
        client.get("/api/users/me", headers={"Authorization": f"Bearer {invalid}"}).status_code
        == 401
    )


def test_upload_validation_and_ownership(client):
    headers = account(client)
    assert upload(client, headers, b"pretend image").status_code == 400
    assert upload(client, headers, b"").status_code == 400
    assert upload(client, headers, plain((64, 64))).status_code == 400
    assert upload(client, headers, b"x" * (10 * 1024 * 1024 + 1)).status_code == 413
    assert upload(client, headers, consent=False).status_code == 403
    photo = upload(client, headers).json()
    assert photo["width"] == 512 and photo["height"] == 512
    others = account(client, "student2")
    assert (
        client.post("/api/ai/check", headers=others, json={"photo_id": photo["id"]}).status_code
        == 404
    )
    assert (
        client.post("/api/photos/crop", headers=others, json={"photo_id": photo["id"]}).status_code
        == 404
    )
    assert client.get("/api/photos", headers=others).json() == []


def test_real_face_quality_and_invalid_inputs(client):
    headers = account(client)
    photo = upload(client, headers).json()
    quality = client.post("/api/ai/check", headers=headers, json={"photo_id": photo["id"]}).json()
    assert quality["passed"] and quality["face_count"] == 1 and not quality["mock"]
    assert quality["faces"][0]["width"] > 0
    assert client.post("/api/ai/check", headers=headers, json={}).status_code == 422
    bad = upload(client, headers, plain()).json()
    quality = client.post("/api/ai/check", headers=headers, json={"photo_id": bad["id"]}).json()
    assert not quality["passed"] and quality["face_count"] == 0 and quality["issues"]
    assert (
        client.post("/api/tasks", headers=headers, json={"photo_id": bad["id"]}).status_code == 400
    )


@pytest.mark.parametrize(
    "spec,size",
    [
        ("one_inch", (295, 413)),
        ("two_inch", (413, 579)),
        ("avatar", (512, 512)),
        ("portrait", (600, 800)),
    ],
)
def test_crop_real_photo(client, spec, size):
    headers = account(client)
    photo = upload(client, headers).json()
    response = client.post(
        "/api/photos/crop", headers=headers, json={"photo_id": photo["id"], "spec": spec}
    )
    assert response.status_code == 200
    result = response.json()
    assert (result["width"], result["height"]) == size and result["id"] != photo["id"]
    assert result["quality"]["passed"]
    with Image.open(settings.UPLOAD_DIR / Path(result["path"]).name) as image:
        assert image.size == size and image.info["dpi"] == (300, 300)
    assert (settings.UPLOAD_DIR / Path(photo["path"]).name).is_file()


def test_multiple_faces_and_blur_are_rejected(tmp_path):
    face = Image.open(FACE)
    double = Image.new("RGB", (1024, 512))
    double.paste(face, (0, 0))
    double.paste(face, (512, 0))
    path = tmp_path / "double.jpg"
    double.save(path)
    assert check_image(str(path))["face_count"] == 2
    assert not check_image(str(path))["passed"]
    from PIL import ImageFilter

    path = tmp_path / "blur.jpg"
    face.filter(ImageFilter.GaussianBlur(8)).save(path)
    assert not check_image(str(path))["passed"]


@pytest.mark.parametrize("route,endpoint", [("local", "/api/tasks"), ("cloud", "/api/ai/tasks")])
def test_task_route_mock_results_and_permissions(client, route, endpoint):
    headers = account(client)
    photo = upload(client, headers).json()
    assert len(client.get("/api/tasks/routes", headers=headers).json()["routes"]) == 2
    response = client.post(
        endpoint,
        headers=headers,
        json={"photo_id": photo["id"], "route": route, "params": {"instruction": "校园背景"}},
    )
    assert response.status_code == 200
    task_id = response.json()["id"]
    task = client.get(f"/api/tasks/{task_id}", headers=headers).json()
    assert task["status"] == "done" and task["progress"] == 100 and task["mock"]
    assert task["results"] and (settings.OUTPUT_DIR / Path(task["results"][0]).name).is_file()
    assert client.get(f"/api/ai/tasks/{task_id}", headers=headers).json()["id"] == task_id
    assert client.post(f"/api/tasks/{task_id}/retry", headers=headers).status_code == 400
    others = account(client, "student2")
    assert client.get(f"/api/tasks/{task_id}", headers=others).status_code == 404
    assert client.post(f"/api/tasks/{task_id}/retry", headers=others).status_code == 404
    assert (
        client.post(
            "/api/tasks", headers=headers, json={"photo_id": photo["id"], "route": "invalid"}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/tasks", headers=headers, json={"photo_id": photo["id"], "template_id": 999}
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/tasks",
            headers=headers,
            json={"photo_id": photo["id"], "params": {"instruction": []}},
        ).status_code
        == 422
    )


def test_failed_task_can_retry(client, monkeypatch):
    from app.providers.local_diffusion import LocalDiffusionProvider

    headers = account(client)
    photo = upload(client, headers).json()
    original = LocalDiffusionProvider.edit_image

    def fail(*args, **kwargs):
        raise RuntimeError("service failed")

    monkeypatch.setattr(LocalDiffusionProvider, "edit_image", fail)
    task_id = client.post(
        "/api/tasks", headers=headers, json={"photo_id": photo["id"], "route": "local"}
    ).json()["id"]
    task = client.get(f"/api/tasks/{task_id}", headers=headers).json()
    assert task["status"] == "failed" and task["error"]
    monkeypatch.setattr(LocalDiffusionProvider, "edit_image", original)
    retry = client.post(f"/api/tasks/{task_id}/retry", headers=headers)
    assert retry.status_code == 200 and retry.json()["id"] != task_id
    assert (
        client.get(f"/api/tasks/{retry.json()['id']}", headers=headers).json()["status"] == "done"
    )


def test_template_filter_and_instruction(client):
    headers = account(client)
    with SessionLocal() as db:
        db.add_all(
            [
                Template(name="毕业照", category="graduation", prompt_hint="穿学士服"),
                Template(name="未上架", category="graduation", active=False),
                Template(name="头像", category="avatar"),
            ]
        )
        db.commit()
    templates = client.get("/api/templates?type=graduation").json()
    assert len(templates) == 1
    photo = upload(client, headers).json()
    response = client.post(
        "/api/tasks",
        headers=headers,
        json={"photo_id": photo["id"], "route": "local", "template_id": templates[0]["id"]},
    )
    assert response.status_code == 200
    with SessionLocal() as db:
        assert db.get(Task, response.json()["id"]).template_id == templates[0]["id"]


def test_cloud_consent_is_enforced_independently(client, monkeypatch):
    monkeypatch.setattr(settings, "REQUIRE_UPLOAD_CONSENT", False)
    headers = account(client)
    photo = upload(client, headers, consent=False).json()
    body = {"photo_id": photo["id"], "route": "cloud"}
    assert client.post("/api/tasks", headers=headers, json=body).status_code == 403
    body["route"] = "local"
    assert client.post("/api/tasks", headers=headers, json=body).status_code == 200


def test_restart_marks_interrupted_task_failed(client):
    from fastapi.testclient import TestClient

    from app.main import app

    headers = account(client)
    photo = upload(client, headers).json()
    with SessionLocal() as db:
        task = Task(user_id=1, photo_id=photo["id"], route="local", status="running", progress=40)
        db.add(task)
        db.commit()
        task_id = task.id
    with TestClient(app) as restarted:
        result = restarted.get(f"/api/tasks/{task_id}", headers=headers).json()
        assert result["status"] == "failed" and "服务重启" in result["error"]
        assert restarted.post(f"/api/tasks/{task_id}/retry", headers=headers).status_code == 200
