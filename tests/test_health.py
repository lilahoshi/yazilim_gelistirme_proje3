from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_home_page_renders():
    resp = client.get("/")
    assert resp.status_code == 200
    assert "resmi akademik danışmanlık" in resp.text
