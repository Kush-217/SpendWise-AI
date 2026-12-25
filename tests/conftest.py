"""Shared pytest fixtures using an isolated temporary SQLite database."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

# Add backend/ to Python path before importing app modules
BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Use isolated temp DB and deterministic secret for tests
_TMP_DIR = tempfile.TemporaryDirectory()
_TEST_DB_PATH = Path(_TMP_DIR.name) / "test_spendwise.db"
_TEST_PENDING_DIR = Path(_TMP_DIR.name) / "pending_imports"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB_PATH.as_posix()}"
os.environ["PENDING_IMPORTS_DIR"] = str(_TEST_PENDING_DIR)
os.environ["SECRET_KEY"] = "test-secret-key-for-automated-suite-only-32chars"
os.environ["GEMINI_API_KEY"] = ""
os.environ["RATE_LIMIT_API_PER_MIN"] = "10000"
os.environ["RATE_LIMIT_AUTH_PER_MIN"] = "1000"
os.environ["RATE_LIMIT_UPLOAD_PER_MIN"] = "1000"

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.database import Base, engine
from app.main import create_app
from app.security import rate_limiter

get_settings.cache_clear()


@pytest.fixture(scope="session", autouse=True)
def dispose_engine_at_end():
    yield
    engine.dispose()
    try:
        _TMP_DIR.cleanup()
    except OSError:
        pass


@pytest.fixture(autouse=True)
def reset_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    rate_limiter.reset()
    yield


@pytest.fixture
def client():
    app = create_app()
    with TestClient(app) as tc:
        yield tc


def register_and_get_headers(client: TestClient, email: str, password: str = "StrongPass123", name: str = "Test User") -> tuple[dict, dict]:
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": name, "password": password, "currency": "INR"},
    )
    assert res.status_code == 201, res.text
    data = res.json()
    headers = {"Authorization": f"Bearer {data['access_token']}"}
    return headers, data["user"]
