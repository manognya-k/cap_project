import os
from pathlib import Path

test_db_path = Path(__file__).resolve().parent / "test_app.db"
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{test_db_path.as_posix()}"
os.environ["REDIS_URL"] = "redis://localhost:6390/0"
os.environ["MONGO_URL"] = "mongodb://localhost:27018"
os.environ["BOOTSTRAP_SAMPLE_DATA"] = "true"

from fastapi.testclient import TestClient

from app.main import app


def test_live_health():
    with TestClient(app) as client:
        response = client.get("/api/v1/health/live")
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "ok"
        assert "service" in body


def test_root():
    with TestClient(app) as client:
        response = client.get("/")
        assert response.status_code == 200
        assert response.json()["message"] == "AI Shopping Assistant API is running"
