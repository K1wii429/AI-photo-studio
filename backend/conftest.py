"""测试使用临时数据库和文件目录，绝不接触开发数据。

必须在导入 app 之前设置环境变量（pydantic-settings 优先级：环境变量 > .env 文件 > 默认值）。
"""
import os
import tempfile
from pathlib import Path

import pytest

_sandbox = tempfile.TemporaryDirectory(prefix="photo-studio-tests-", ignore_cleanup_errors=True)
_root = Path(_sandbox.name)
os.environ["DATABASE_URL"] = f"sqlite:///{_root / 'tests.db'}"
os.environ["UPLOAD_DIR"] = str(_root / "uploads")
os.environ["OUTPUT_DIR"] = str(_root / "outputs")
# 强制 mock 模式：测试不调用真实千问 API、不产生费用
os.environ["DASHSCOPE_API_KEY"] = ""
os.environ["TOKENDANCE_API_KEY"] = ""
os.environ["CLOUD_PROVIDER"] = "dashscope"
os.environ["CLOUD_QUOTA_DB"] = str(_root / "cloud_usage.db")
# Unit tests must not load production multi-GB weights from the developer .env.
os.environ["LOCAL_DIFFUSION_MODEL"] = str(_root / "unconfigured-test-model")


@pytest.fixture(scope="session", autouse=True)
def _dispose_engine_at_exit():
    """测试用完释放数据库连接。

    Windows 上文件被占用时无法删除临时目录（WinError 32），
    先 dispose 引擎可以释放锁，配合 ignore_cleanup_errors 双保险。
    """
    yield
    from app.core.database import engine

    engine.dispose()
    _sandbox.cleanup()



@pytest.fixture(autouse=True)
def fresh_database():
    """每个测试前重建全部表，保证用例之间互不污染。"""
    from app import models  # noqa: F401
    from app.core.database import Base, engine

    if Path(engine.url.database or '').resolve() != (_root / 'tests.db').resolve():
        raise RuntimeError('拒绝重建非隔离测试数据库：请在导入应用之前加载 conftest')
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as client:
        yield client
