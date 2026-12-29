"""
P3-15 — AI Öneri Geçmişi Veri Tabanı Kaydı ve Kullanıcı Kararı Testleri (FR-08, AC-06, AC-07, NFR-03)
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import sessionmaker

from app.ai.advisor import ADVISORY_NOTICE
from app.db.database import Base, enable_foreign_keys, get_db
from app.db.models import AI_Oneri, OneriDers
from app.main import app

DATA_PATH = Path(__file__).resolve().parent.parent / "docs" / "data" / "sentetik_test_verisi.json"
FORBIDDEN_KEYS = {
    "ad_soyad",
    "tc_no",
    "tckn",
    "eposta",
    "email",
    "telefon",
    "sifre",
    "password",
    "api_key",
    "ai_api_key",
}


def _assert_no_sensitive_keys(payload: object) -> None:
    if isinstance(payload, dict):
        for k, v in payload.items():
            assert k.lower() not in FORBIDDEN_KEYS, f"Yasaklı alan bulundu: {k}"
            _assert_no_sensitive_keys(v)
    elif isinstance(payload, list):
        for item in payload:
            _assert_no_sensitive_keys(item)


@pytest.fixture
def history_env(tmp_path):
    db_file = tmp_path / "p3_15_history.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    event.listen(engine, "connect", enable_foreign_keys)
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def _override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as client:
            yield client, TestingSession
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def _seed_via_api(client: TestClient) -> dict:
    with DATA_PATH.open(encoding="utf-8") as f:
        data = json.load(f)

    term = client.post(
        "/api/terms",
        json={"yil": "2026-2027", "ad": "Güz", "max_akts": 30},
    ).json()

    for c in data["dersler"]:
        client.post(
            "/api/courses",
            json={
                "kod": c["kod"],
                "ad": c["ad"],
                "akts": c["akts"],
                "zaman_dilimi": c["zaman_dilimi"],
            },
        )
    courses = {c["kod"]: c["id"] for c in client.get("/api/courses").json()}
    for c in data["dersler"]:
        if c.get("onkosul"):
            client.put(f"/api/courses/{courses[c['kod']]}", json={"onkosul": c["onkosul"]})

    student = client.post(
        "/api/students",
        json={
            "takma_ad": "ogrenci_01",
            "seviye": 2,
            "hedef": "Veri Bilimi ve Yapay Zekâ",
        },
    ).json()
    for code in ("BIL101", "MAT101", "BIL102"):
        client.post(
            f"/api/students/{student['id']}/records",
            json={"ders_kodu": code, "durum": "tamamlandi", "sonuc": "gecti"},
        )
    return {"student": student, "term": term, "courses": courses}


def test_ai_recommend_persists_master_detail_and_history_endpoints(history_env):
    client, SessionCls = history_env
    seeded = _seed_via_api(client)
    sid = seeded["student"]["id"]
    tid = seeded["term"]["id"]

    # 1. Öneri üret -> AI_Oneri + OneriDers kaydedilmeli (taslak plan otomatik açılır)
    resp = client.post("/api/ai/recommend", json={"ogrenci_id": sid, "donem_id": tid})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["available"] is True
    assert body["oneri_id"] is not None
    assert body["plan_id"] is not None
    assert body["durum"] == "beklemede"
    assert body["olusturma_tarihi"] is not None
    _assert_no_sensitive_keys(body)

    oneri_id = body["oneri_id"]

    # DB doğrudan kontrolü
    with SessionCls() as db:
        assert db.scalar(select(func.count(AI_Oneri.id))) == 1
        assert db.scalar(select(func.count(OneriDers.ders_id))) == len(body["onerilen_dersler"])

    # 2. Geçmiş listeleme ve tekil detay
    listed = client.get(f"/api/ai/recommendations?ogrenci_id={sid}")
    assert listed.status_code == 200
    items = listed.json()
    assert len(items) == 1
    assert items[0]["id"] == oneri_id
    assert items[0]["model_surumu"] == body["model_surumu"]
    assert items[0]["durum"] == "beklemede"
    assert items[0]["karar_tarihi"] is None
    assert items[0]["notice"] == ADVISORY_NOTICE
    assert len(items[0]["dersler"]) == len(body["onerilen_dersler"])
    _assert_no_sensitive_keys(items)

    detail = client.get(f"/api/ai/recommendations/{oneri_id}")
    assert detail.status_code == 200
    assert detail.json()["id"] == oneri_id

    # Var olmayan kayıt -> 404
    assert client.get("/api/ai/recommendations/99999").status_code == 404


def test_ai_recommendation_decision_updates_status_and_timestamp(history_env):
    client, _ = history_env
    seeded = _seed_via_api(client)
    sid = seeded["student"]["id"]
    tid = seeded["term"]["id"]

    rec1 = client.post("/api/ai/recommend", json={"ogrenci_id": sid, "donem_id": tid}).json()
    rec2 = client.post("/api/ai/recommend", json={"ogrenci_id": sid, "donem_id": tid}).json()
    assert rec1["oneri_id"] != rec2["oneri_id"]
    assert rec1["plan_id"] == rec2["plan_id"]

    # 1. öneriyi reddet ("red" -> "reddedildi" normalize edilir)
    r_red = client.patch(
        f"/api/ai/recommendations/{rec1['oneri_id']}/decision",
        json={"durum": "red"},
    )
    assert r_red.status_code == 200, r_red.text
    assert r_red.json()["durum"] == "reddedildi"
    assert r_red.json()["karar_tarihi"] is not None

    # 2. öneriyi önce düzenlendi, sonra kabul yap
    r_edit = client.patch(
        f"/api/ai/recommendations/{rec2['oneri_id']}/decision",
        json={"durum": "duzenlendi"},
    )
    assert r_edit.status_code == 200
    assert r_edit.json()["durum"] == "duzenlendi"

    r_ok = client.patch(
        f"/api/ai/recommendations/{rec2['oneri_id']}/decision",
        json={"durum": "kabul"},
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["durum"] == "kabul"
    assert r_ok.json()["karar_tarihi"] is not None

    # Durum filtresi doğrulaması
    only_accepted = client.get(f"/api/ai/recommendations?ogrenci_id={sid}&durum=kabul").json()
    assert [i["id"] for i in only_accepted] == [rec2["oneri_id"]]

    # Geçersiz durum -> 422, olmayan id -> 404
    bad = client.patch(
        f"/api/ai/recommendations/{rec2['oneri_id']}/decision",
        json={"durum": "onaylandi"},
    )
    assert bad.status_code == 422
    assert (
        client.patch(
            "/api/ai/recommendations/99999/decision",
            json={"durum": "kabul"},
        ).status_code
        == 404
    )


def test_ai_fallback_does_not_write_empty_db_record(history_env, monkeypatch):
    """AC-06: available=False fallback durumunda AI_Oneri ve OneriDers'e boş kayıt yazılmaz."""
    client, SessionCls = history_env
    seeded = _seed_via_api(client)
    sid = seeded["student"]["id"]
    tid = seeded["term"]["id"]

    def _fake_fallback(**kwargs):
        return {
            "available": False,
            "provider": "ollama",
            "model_surumu": "ollama/qwen2.5:3b",
            "ozet": "AI öneri servisi şu anda kullanılamıyor.",
            "gerekce": "Manuel ders planlama kesintisiz devam ediyor.",
            "onerilen_dersler": [],
            "toplam_akts": 0,
            "akts_uygun": True,
            "kural_gecerli": False,
            "uyarilar": ["AI öneri servisi şu anda kullanılamıyor."],
            "elenen_kodlar": [],
            "notice": ADVISORY_NOTICE,
        }

    monkeypatch.setattr("app.api.service.recommend_courses", _fake_fallback)

    resp = client.post("/api/ai/recommend", json={"ogrenci_id": sid, "donem_id": tid})
    assert resp.status_code == 200
    body = resp.json()
    assert body["available"] is False
    assert body["oneri_id"] is None

    with SessionCls() as db:
        assert db.scalar(select(func.count(AI_Oneri.id))) == 0
        assert db.scalar(select(func.count(OneriDers.ders_id))) == 0


def test_eliminated_k01_codes_not_inserted_into_oneri_ders_but_logged_in_uyari(
    history_env, monkeypatch
):
    """AC-05 / P3-15: K-01 ile elenen katalog dışı ders OneriDers FK'sını bozmaz, uyari alanına yazılır."""
    client, SessionCls = history_env
    seeded = _seed_via_api(client)
    sid = seeded["student"]["id"]
    tid = seeded["term"]["id"]

    def _fake_with_hallucination(**kwargs):
        return {
            "available": True,
            "provider": "ollama",
            "model_surumu": "ollama/qwen2.5:3b",
            "ozet": "Veri Bilimi önerisi",
            "gerekce": "BIL201 temel oluşturur.",
            "onerilen_dersler": [
                {
                    "kod": "BIL201",
                    "ad": "Veri Yapıları",
                    "akts": 6,
                    "gerekce": "Temel ders",
                    "onkosul_uygun": True,
                }
            ],
            "toplam_akts": 6,
            "akts_uygun": True,
            "kural_gecerli": False,
            "uyarilar": ["Katalog dışı ders elendi: BIL999"],
            "elenen_kodlar": ["BIL999"],
            "notice": ADVISORY_NOTICE,
        }

    monkeypatch.setattr("app.api.service.recommend_courses", _fake_with_hallucination)

    resp = client.post("/api/ai/recommend", json={"ogrenci_id": sid, "donem_id": tid})
    assert resp.status_code == 200
    body = resp.json()
    assert body["oneri_id"] is not None

    detail = client.get(f"/api/ai/recommendations/{body['oneri_id']}").json()
    assert [d["kod"] for d in detail["dersler"]] == ["BIL201"]
    assert "BIL999" in (detail["uyari"] or "")

    with SessionCls() as db:
        assert db.scalar(select(func.count(OneriDers.ders_id))) == 1
