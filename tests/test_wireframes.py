"""P3-06 — Wireframe ekranlarının açıldığını doğrulayan basit testler."""

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


@pytest.mark.parametrize("path", ["/wireframe/", "/wireframe/pano", "/wireframe/gecmis",
                                  "/wireframe/plan", "/wireframe/oneri", "/wireframe/danisman"])
def test_wireframe_pages_render(path):
    resp = client.get(path)
    assert resp.status_code == 200
    assert "WIREFRAME" in resp.text


def test_plan_shows_rule_warnings_without_ai():
    resp = client.get("/wireframe/plan")
    assert "Kural Kontrolü" in resp.text
    assert "Zaman çakışması" in resp.text  # BIL202 ve SEC201 aynı saatte


def test_recommendation_shows_advisory_notice_and_decision_buttons():
    resp = client.get("/wireframe/oneri")
    assert "resmi akademik danışmanlık" in resp.text
    assert "Kabul et" in resp.text and "Reddet" in resp.text


def test_recommendation_fallback_when_ai_unavailable():
    resp = client.get("/wireframe/oneri?durum=kapali")
    assert "ulaşılamıyor" in resp.text
    assert "Manuel planlamaya dön" in resp.text
