"""P3-09 — Gerçek veri tabanına bağlı ekranların testleri."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.db import seed
from app.db.database import enable_foreign_keys, get_db
from app.main import app
from app.ui.screens import latest_term, slot_label, term_label, weekly_schedule


@pytest.fixture
def empty_client(tmp_path, monkeypatch):
    """Geçici, boş veri tabanı; seed de aynı veri tabanına yazar."""
    engine = create_engine(
        f"sqlite:///{tmp_path / 'ekran.db'}", connect_args={"check_same_thread": False}
    )
    event.listen(engine, "connect", enable_foreign_keys)
    session_factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    monkeypatch.setattr(seed, "engine", engine)
    monkeypatch.setattr(seed, "SessionLocal", session_factory)

    def _override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


@pytest.fixture
def client(empty_client):
    seed.run_seed()
    return empty_client


def _student_id(client, alias):
    return next(s["id"] for s in client.get("/api/students").json() if s["takma_ad"] == alias)


def _pano(client, alias):
    resp = client.get("/pano", params={"ogrenci_id": _student_id(client, alias)})
    assert resp.status_code == 200
    return resp.text


def _eligible_section(text):
    return text.split('id="uygun-baslik"')[1].split("<dialog")[0]


def _save_plan(client, alias, codes, year=2026, term="guz"):
    term_id = next(
        t["id"] for t in client.get("/api/terms").json() if (t["yil"], t["ad"]) == (year, term)
    )
    resp = client.post(
        "/api/plans",
        json={"ogrenci_id": _student_id(client, alias), "donem_id": term_id, "ders_kodlari": codes},
    )
    assert resp.status_code == 201, resp.text


def test_empty_database_explains_seed_command(empty_client):
    resp = empty_client.get("/pano")
    assert resp.status_code == 200
    assert "python -m app.db.seed" in resp.text


def test_unknown_student_is_404_with_picker(client):
    resp = client.get("/pano", params={"ogrenci_id": 9999})
    assert resp.status_code == 404
    assert "Öğrenci bulunamadı" in resp.text
    assert "ogrenci_01" in resp.text


def test_selected_student_summary_comes_from_db(client):
    text = _pano(client, "ogrenci_03")
    assert "<h1>ogrenci_03</h1>" in text
    assert "Siber Güvenlik ve Ağ Sistemleri" in text
    assert "<dt>AKTS tamamlandı</dt><dd>30</dd>" in text
    assert "<dt>ders geçildi</dt><dd>5</dd>" in text
    assert "henüz ders seçilmedi" in text


def test_eligible_courses_follow_prerequisites(client):
    section = _eligible_section(_pano(client, "ogrenci_01"))
    for code in ("BIL201", "BIL202", "BIL204", "SEC201"):
        assert code in section
    for code in ("BIL101", "BIL301", "BIL401"):  # geçilmiş / ön koşulu eksik
        assert code not in section


def test_failed_course_is_offered_as_repeat_and_in_progress_is_hidden(client):
    sid = _student_id(client, "ogrenci_04")
    client.post(f"/api/students/{sid}/records", json={"ders_kodu": "BIL102", "durum": "devam_ediyor"})
    text = _pano(client, "ogrenci_04")
    section = _eligible_section(text)
    assert "MAT101" in section and "tekrar" in section
    assert "BIL102" not in section
    assert "BIL204" not in section  # ön koşulu MAT101'den kalındı
    assert "<dt>ders sürüyor</dt><dd>1</dd>" in text
    assert "<dt>ders tekrar edilecek</dt><dd>1</dd>" in text


def test_valid_plan_of_latest_term_is_shown(client):
    _save_plan(client, "ogrenci_01", ["SEC201"], year=2025, term="bahar")
    _save_plan(client, "ogrenci_01", ["BIL201", "BIL202", "BIL204"])
    text = _pano(client, "ogrenci_01")
    assert "2026-2027 Güz planı" in text
    assert "<strong>17</strong> / 30 AKTS" in text
    assert "tüm akademik kurallara uyuyor" in text
    assert "ders-cakisma" not in text


def test_conflicting_plan_shows_rule_message_and_marks_schedule(client):
    _save_plan(client, "ogrenci_01", ["BIL202", "SEC201"])
    text = _pano(client, "ogrenci_01")
    assert text.count("Ders saati çakışması: BIL202 ve SEC201") == 1
    assert text.count("ders-cakisma") == 2


def test_over_limit_plan_shows_excess(client):
    _save_plan(client, "ogrenci_03", ["BIL301", "BIL302", "BIL305", "BIL308", "BIL204", "SEC201"])
    text = _pano(client, "ogrenci_03")
    assert "3 AKTS fazla" in text
    assert "Dönem AKTS sınırı aşıldı: 33/30 AKTS" in text


def test_profile_update_is_visible_and_escaped(client):
    sid = _student_id(client, "ogrenci_01")
    client.put(f"/api/students/{sid}", json={"seviye": 3, "hedef": "<b>Robotik</b>"})
    text = _pano(client, "ogrenci_01")
    assert "3. sınıf" in text
    assert "&lt;b&gt;Robotik" in text and "<b>Robotik" not in text


def test_term_and_slot_helpers():
    terms = [{"yil": 2025, "ad": "guz"}, {"yil": 2025, "ad": "yaz"}, {"yil": 2025, "ad": "bahar"}]
    assert term_label(latest_term(terms)) == "2025-2026 Yaz"
    assert latest_term([]) is None
    assert slot_label("CAR-09:00") == "Çarşamba 09:00"
    assert slot_label(None) == "Saati belirsiz"
    assert slot_label("online") == "online"
    assert weekly_schedule([{"kod": "X", "zaman_dilimi": None}]) == []
