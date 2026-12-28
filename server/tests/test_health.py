from fastapi.testclient import TestClient

from app import main
from app.main import app

client = TestClient(app)


def test_health_ok():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_sin_base(monkeypatch):
    monkeypatch.setattr(main, "ping", lambda: False)
    response = client.get("/health")
    assert response.status_code == 503
