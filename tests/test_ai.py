"""
P3-13 — AI Öneri Servisi Birim ve API Entegrasyon Testleri
"""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.ai.advisor import (
    ADVISORY_NOTICE,
    MAX_RESPONSE_BYTES,
    build_ai_payload,
    process_ai_raw_output,
    recommend_courses,
)
from app.db.database import enable_foreign_keys, get_db
from app.main import app

DATA_PATH = Path(__file__).resolve().parent.parent / "docs" / "data" / "sentetik_test_verisi.json"

SAMPLE_CATALOG = {
    "BIL101": {"kod": "BIL101", "ad": "Programlamaya Giriş", "akts": 6, "onkosullar": [], "zaman_dilimi": "PZT-09:00"},
    "MAT101": {"kod": "MAT101", "ad": "Matematik I", "akts": 6, "onkosullar": [], "zaman_dilimi": "SAL-09:00"},
    "BIL102": {"kod": "BIL102", "ad": "Nesne Yönelimli Programlama", "akts": 6, "onkosullar": ["BIL101"], "zaman_dilimi": "CAR-09:00"},
    "BIL201": {"kod": "BIL201", "ad": "Veri Yapıları", "akts": 6, "onkosullar": ["BIL101"], "zaman_dilimi": "PZT-13:00"},
    "BIL202": {"kod": "BIL202", "ad": "Veri Tabanı Yönetim Sistemleri", "akts": 6, "onkosullar": ["BIL102"], "zaman_dilimi": "SAL-13:00"},
    "BIL204": {"kod": "BIL204", "ad": "Ayrık Matematik", "akts": 5, "onkosullar": ["MAT101"], "zaman_dilimi": "PER-09:00"},
    "SEC201": {"kod": "SEC201", "ad": "Teknik İletişim ve Etik", "akts": 4, "onkosullar": [], "zaman_dilimi": "SAL-13:00"},
}


@pytest.fixture
def ai_api_env(tmp_path: Path):
    db_path = tmp_path / "test_ai.db"
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    event.listen(engine, "connect", enable_foreign_keys)
    testing_session = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def _override_get_db():
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    client = TestClient(app)
    try:
        yield client
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def _mock_ollama_client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_build_ai_payload_minimizes_data_nfr03():
    payload = build_ai_payload(
        student_goal="Veri Bilimi ve Yapay Zekâ",
        student_level=2,
        term_year=2026,
        term_name="guz",
        max_ects=30,
        completed_courses=["bil101", "MAT101"],
        course_catalog=SAMPLE_CATALOG,
    )
    assert set(payload.keys()) == {
        "hedef",
        "seviye",
        "donem",
        "tamamlanan_dersler",
        "aday_katalog",
    }
    for forbidden in ("ogrenci_id", "takma_ad", "plan_id", "ad_soyad", "tc_no", "eposta"):
        assert forbidden not in payload
    assert payload["tamamlanan_dersler"] == ["BIL101", "MAT101"]


def test_mock_provider_returns_valid_recommendation_ac04():
    res = recommend_courses(
        student_goal="Veri Bilimi ve Yapay Zekâ",
        student_level=2,
        term_year=2026,
        term_name="guz",
        max_ects=30,
        completed_courses=["BIL101", "MAT101", "BIL102"],
        course_catalog=SAMPLE_CATALOG,
        provider="mock",
    )
    assert res["available"] is True
    assert res["provider"] == "mock"
    assert res["kural_gecerli"] is True
    assert res["akts_uygun"] is True
    assert res["notice"] == ADVISORY_NOTICE
    assert res["elenen_kodlar"] == []
    codes = {c["kod"] for c in res["onerilen_dersler"]}
    assert "BIL201" in codes
    assert "BIL202" in codes
    assert "BIL101" not in codes


def test_hallucinated_course_is_eliminated_k01_ac05():
    raw = json.dumps(
        {
            "ozet": "Öneri özeti",
            "genel_gerekce": "Hedefle uyumlu.",
            "onerilen_dersler": [
                {"kod": "BIL201", "gerekce": "Temel ders"},
                {"kod": "BIL999", "gerekce": "Halüsinasyon ders"},
            ],
        }
    )
    res = process_ai_raw_output(
        raw,
        provider="ollama",
        model_surumu="ollama/qwen2.5:3b",
        completed_courses=["BIL101"],
        course_catalog=SAMPLE_CATALOG,
        max_ects=30,
    )
    assert res["available"] is True
    assert res["elenen_kodlar"] == ["BIL999"]
    assert [c["kod"] for c in res["onerilen_dersler"]] == ["BIL201"]
    assert res["kural_gecerli"] is False
    assert any("K-01" in w and "BIL999" in w for w in res["uyarilar"])


def test_rule_conflict_in_ai_output_is_flagged_ac05():
    raw = json.dumps(
        {
            "ozet": "Çakışmalı öneri",
            "genel_gerekce": "Test",
            "onerilen_dersler": [
                {"kod": "BIL202", "gerekce": "VTYS"},
                {"kod": "SEC201", "gerekce": "Seçmeli"},
            ],
        }
    )
    res = process_ai_raw_output(
        raw,
        provider="ollama",
        model_surumu="ollama/qwen2.5:3b",
        completed_courses=[],
        course_catalog=SAMPLE_CATALOG,
        max_ects=10,
    )
    assert res["available"] is True
    assert res["kural_gecerli"] is False
    assert res["onerilen_dersler"][0]["onkosul_uygun"] is False
    assert any("ön koşul" in w for w in res["uyarilar"])
    assert any("çakışma" in w.lower() for w in res["uyarilar"])


def test_ollama_connect_error_returns_safe_fallback_ac06():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused", request=request)

    res = recommend_courses(
        student_goal="Veri Bilimi",
        student_level=2,
        term_year=2026,
        term_name="guz",
        max_ects=30,
        completed_courses=["BIL101"],
        course_catalog=SAMPLE_CATALOG,
        provider="ollama",
        model="qwen2.5:3b",
        http_client=_mock_ollama_client(handler),
    )
    assert res["available"] is False
    assert res["onerilen_dersler"] == []
    assert res["notice"] == ADVISORY_NOTICE
    assert any("ulaşılamadı" in w for w in res["uyarilar"])


def test_ollama_timeout_returns_safe_fallback_ac06():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Timed out", request=request)

    res = recommend_courses(
        student_goal="Veri Bilimi",
        student_level=2,
        term_year=2026,
        term_name="guz",
        max_ects=30,
        completed_courses=["BIL101"],
        course_catalog=SAMPLE_CATALOG,
        provider="ollama",
        model="qwen2.5:3b",
        timeout_seconds=15,
        http_client=_mock_ollama_client(handler),
    )
    assert res["available"] is False
    assert "zaman aşımına" in res["ozet"]
    assert res["notice"] == ADVISORY_NOTICE


def test_ollama_malformed_json_and_oversized_response_fallback():
    def bad_json_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"message": {"content": "{not-valid-json"}})

    res_bad = recommend_courses(
        student_goal="Veri Bilimi",
        student_level=2,
        term_year=2026,
        term_name="guz",
        max_ects=30,
        completed_courses=[],
        course_catalog=SAMPLE_CATALOG,
        provider="ollama",
        http_client=_mock_ollama_client(bad_json_handler),
    )
    assert res_bad["available"] is False
    assert "bozuk" in res_bad["uyarilar"][0].lower()

    def big_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"x" * (MAX_RESPONSE_BYTES + 100))

    res_big = recommend_courses(
        student_goal="Veri Bilimi",
        student_level=2,
        term_year=2026,
        term_name="guz",
        max_ects=30,
        completed_courses=[],
        course_catalog=SAMPLE_CATALOG,
        provider="ollama",
        http_client=_mock_ollama_client(big_handler),
    )
    assert res_big["available"] is False
    assert res_big["onerilen_dersler"] == []


def test_ollama_success_path_parses_and_validates():
    captured: dict = {}

    def ok_handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json={
                "message": {
                    "content": json.dumps(
                        {
                            "ozet": "Uygun plan hazırlandı.",
                            "genel_gerekce": "Ön koşullar sağlandı.",
                            "onerilen_dersler": [
                                {"kod": "BIL201", "gerekce": "Veri Yapıları temeli"}
                            ],
                        }
                    )
                }
            },
        )

    res = recommend_courses(
        student_goal="Veri Bilimi",
        student_level=2,
        term_year=2026,
        term_name="guz",
        max_ects=30,
        completed_courses=["BIL101"],
        course_catalog=SAMPLE_CATALOG,
        provider="ollama",
        model="qwen2.5:3b",
        http_client=_mock_ollama_client(ok_handler),
    )
    assert res["available"] is True
    assert res["kural_gecerli"] is True
    assert res["toplam_akts"] == 6
    assert res["model_surumu"] == "ollama/qwen2.5:3b"
    assert captured["body"]["format"] == "json"
    assert captured["body"]["options"]["num_predict"] == 512
    assert captured["body"]["options"]["temperature"] == 0.2


def test_api_ai_recommend_endpoint(ai_api_env):
    client = ai_api_env
    with DATA_PATH.open(encoding="utf-8") as f:
        data = json.load(f)

    term = client.post("/api/terms", json={"yil": "2026-2027", "ad": "Güz", "max_akts": 30}).json()
    for c in data["dersler"]:
        client.post(
            "/api/courses",
            json={"kod": c["kod"], "ad": c["ad"], "akts": c["akts"], "zaman_dilimi": c["zaman_dilimi"]},
        )
    courses = {c["kod"]: c["id"] for c in client.get("/api/courses").json()}
    for c in data["dersler"]:
        if c.get("onkosul"):
            client.put(f"/api/courses/{courses[c['kod']]}", json={"onkosul": c["onkosul"]})

    student = client.post(
        "/api/students",
        json={"takma_ad": "ogrenci_01", "seviye": 2, "hedef": "Veri Bilimi ve Yapay Zekâ"},
    ).json()
    for code in ("BIL101", "MAT101", "BIL102"):
        client.post(
            f"/api/students/{student['id']}/records",
            json={"ders_kodu": code, "durum": "tamamlandi", "sonuc": "gecti"},
        )

    resp = client.post(
        "/api/ai/recommend",
        json={"ogrenci_id": student["id"], "donem_id": term["id"]},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["available"] is True
    assert body["kural_gecerli"] is True
    assert body["notice"] == ADVISORY_NOTICE
    assert len(body["onerilen_dersler"]) > 0

    # Var olmayan öğrenci -> 404
    missing = client.post("/api/ai/recommend", json={"ogrenci_id": 99999})
    assert missing.status_code == 404
