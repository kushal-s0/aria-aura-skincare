import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Force isolated temp SQLite database before importing app modules
_tmp_dir = tempfile.mkdtemp(prefix="aria_test_")
_test_db_path = Path(_tmp_dir) / "test_aria.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_test_db_path.as_posix()}"
os.environ["WORKSPACE_SECRET"] = "test-secret-for-pytest-isolation"
os.environ["GROQ_API_KEY"] = "gsk_test_fake_key_for_mocked_tests"

from app.core.database import Base, engine, reconfigure_database, SessionLocal  # noqa: E402
from app.core.security import rate_limiter  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture()
def client(tmp_path):
    db_file = tmp_path / "aria_case.db"
    reconfigure_database(f"sqlite:///{db_file.as_posix()}")
    from app.core.database import engine as fresh_engine
    Base.metadata.create_all(bind=fresh_engine)
    rate_limiter.reset()
    with TestClient(app) as c:
        yield c
    fresh_engine.dispose()


@pytest.fixture()
def db_session(client):
    from app.core.database import SessionLocal as FreshSession
    session = FreshSession()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def workspace_headers(client):
    resp = client.post("/api/workspace/bootstrap")
    assert resp.status_code == 200
    data = resp.json()
    return {
        "X-Workspace-Id": data["workspace_id"],
        "X-Workspace-Token": data["workspace_token"],
    }, data["workspace_id"]
