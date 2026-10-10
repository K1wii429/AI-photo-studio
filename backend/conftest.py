"""测试使用临时数据库和文件目录，绝不接触开发数据。"""

import os
import tempfile
from pathlib import Path

import pytest

_sandbox = tempfile.TemporaryDirectory(prefix="photo-studio-tests-")
_root = Path(_sandbox.name)
os.environ["DATABASE_URL"] = f"sqlite:///{_root / 'tests.db'}"
os.environ["UPLOAD_DIR"] = str(_root / "uploads")
os.environ["OUTPUT_DIR"] = str(_root / "outputs")
os.environ["DASHSCOPE_API_KEY"] = ""


@pytest.fixture(scope="session", autouse=True)
def release_database():
    yield
    from app.core.database import engine
    engine.dispose()
    _sandbox.cleanup()


@pytest.fixture(autouse=True)
def fresh_database():
    from app import models  # noqa: F401
    from app.core.database import Base, engine

    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as client:
        yield client
