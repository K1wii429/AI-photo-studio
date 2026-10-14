"""A premature application import must never let pytest rebuild a real database."""
import os
import sqlite3
import subprocess
import sys
from pathlib import Path


def test_preloaded_application_database_is_rejected_before_drop(tmp_path):
    database = tmp_path / 'existing-development.db'
    script = '''
from app.core.database import Base, engine, SessionLocal
from app.models import User
Base.metadata.create_all(engine)
with SessionLocal() as db:
    db.add(User(username='preserved-record', password_hash='test-only-hash', role='user'))
    db.commit()
import pytest
raise SystemExit(pytest.main(['tests/test_health.py', '-q']))
'''
    env = {**os.environ, 'DATABASE_URL': f'sqlite:///{database.as_posix()}',
           'PYTHONIOENCODING': 'utf-8'}
    result = subprocess.run([sys.executable, '-c', script], env=env,
                            cwd=Path(__file__).parents[1], capture_output=True,
                            text=True, encoding='utf-8', timeout=30)
    assert result.returncode != 0
    assert '拒绝重建非隔离测试数据库' in result.stdout + result.stderr
    with sqlite3.connect(database) as db:
        assert db.execute('SELECT username FROM users').fetchall() == [('preserved-record',)]
