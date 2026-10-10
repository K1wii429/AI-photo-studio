"""pytest 全局配置：测试使用独立的临时数据库，避免污染开发数据、也避免重复运行冲突。

必须在导入 app 之前设置环境变量（pydantic-settings 优先级：环境变量 > .env 文件 > 默认值）。
"""
import os
import tempfile
from pathlib import Path

_TEST_DB = Path(tempfile.gettempdir()) / "ai_photo_studio_test.db"
if _TEST_DB.exists():
    _TEST_DB.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB.as_posix()}"
