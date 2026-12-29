"""P3-09 — Gerçek veri tabanına bağlı ekranların testleri."""

import json
import re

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


def _gecmis(client, alias, **params):
    resp = client.get("/gecmis", params={"ogrenci_id": _student_id(client, alias), **params})
    assert resp.status_code == 200
    return resp.text


def _listed_codes(text):
    return re.findall(r'<span class="kod">(\w+)</span>', text)


def test_history_groups_records_by_term_newest_first(client):
    _save_plan(client, "ogrenci_01", ["BIL201", "BIL204"])
    text = _gecmis(client, "ogrenci_01")
    assert re.findall(r"<h2>(.*?)</h2>", text) == [
        "2026-2027 Güz",
        "2025-2026 Bahar",
        "2025-2026 Güz",
    ]
    assert _listed_codes(text) == ["BIL201", "BIL204", "BIL102", "BIL101", "MAT101"]
    assert "11 AKTS planlandı" in text and "12 AKTS geçildi" in text
    assert "<strong>18 AKTS</strong> tamamlandı" in text


def test_history_filters_by_each_status(client):
    sid = _student_id(client, "ogrenci_04")
    client.post(f"/api/students/{sid}/records", json={"ders_kodu": "BIL102", "durum": "devam_ediyor"})
    _save_plan(client, "ogrenci_04", ["BIL201"])
    expected = {
        "tamamlandi": ["BIL101"],
        "devam_ediyor": ["BIL102"],
        "basarisiz": ["MAT101"],
        "planlandi": ["BIL201"],
    }
    for status, codes in expected.items():
        assert _listed_codes(_gecmis(client, "ogrenci_04", durum=status)) == codes
    assert "AKTS geçildi" not in _gecmis(client, "ogrenci_04", durum="basarisiz")
    text = _gecmis(client, "ogrenci_04")
    assert "Tümü <span>4</span>" in text
    assert "Dönemi belirtilmemiş" in text  # BIL102 dönemsiz eklendi
    assert len(_listed_codes(_gecmis(client, "ogrenci_04", durum="gecersiz"))) == 4


def test_failing_grade_is_not_shown_as_completed(client):
    sid = _student_id(client, "ogrenci_02")
    resp = client.post(
        f"/api/students/{sid}/records",
        json={"ders_kodu": "MAT101", "durum": "tamamlandi", "sonuc": "FF"},
    )
    assert resp.status_code == 201, resp.text
    text = _gecmis(client, "ogrenci_02", durum="basarisiz")
    assert _listed_codes(text) == ["MAT101"] and "Not: FF" in text
    assert "<dt>ders tekrar edilecek</dt><dd>1</dd>" in _pano(client, "ogrenci_02")


def test_history_does_not_repeat_planned_course_once_recorded(client):
    _save_plan(client, "ogrenci_01", ["BIL102"], year=2025, term="bahar")
    assert _listed_codes(_gecmis(client, "ogrenci_01")).count("BIL102") == 1


def test_history_empty_states_and_unknown_student(client):
    assert "henüz ders kaydı veya planı yok" in _gecmis(client, "ogrenci_02")
    assert "Tüm dersleri göster" in _gecmis(client, "ogrenci_01", durum="basarisiz")
    assert client.get("/gecmis", params={"ogrenci_id": 9999}).status_code == 404


def test_menu_keeps_selected_student(client):
    sid = _student_id(client, "ogrenci_03")
    assert f'href="/gecmis?ogrenci_id={sid}"' in _pano(client, "ogrenci_03")
    assert f'href="/pano?ogrenci_id={sid}"' in _gecmis(client, "ogrenci_03")


def _plan(client, alias, **params):
    resp = client.get("/plan", params={"ogrenci_id": _student_id(client, alias), **params})
    assert resp.status_code == 200
    return resp.text


def _inputs(text, attribute):
    """Verilen özniteliğe (checked/disabled) sahip ders kutularının kodları."""
    boxes = re.findall(r'<input type="checkbox" name="ders" value="(\w+)"([^>]*)>', text)
    return [code for code, rest in boxes if attribute in rest.split()]


def test_plan_page_marks_passed_and_missing_prerequisites(client):
    text = _plan(client, "ogrenci_01")
    assert _inputs(text, "disabled") == ["BIL101", "BIL102", "MAT101"]
    assert _inputs(text, "checked") == []
    assert "önce BIL201 geçilmeli" in text
    assert "Henüz ders seçilmedi" in text


@pytest.mark.parametrize("status", ["taslak", "kaydedildi"])
def test_ac01_saved_plan_is_restored_on_reload(client, status):
    """Ekranın gönderdiği istekle kaydedilen plan, yeni bir oturumda eksiksiz geri gelir."""
    sid = _student_id(client, "ogrenci_01")
    page = _plan(client, "ogrenci_01")
    term_id = int(re.search(r'data-donem="(\d+)"', page).group(1))
    codes = ["BIL201", "BIL202", "BIL204"]
    created = client.post(
        "/api/plans",
        json={"ogrenci_id": sid, "donem_id": term_id, "durum": status, "ders_kodlari": codes},
    )
    assert created.status_code == 201, created.text

    page = TestClient(app).get("/plan", params={"ogrenci_id": sid}).text
    assert _inputs(page, "checked") == codes
    assert f'data-plan="{created.json()["id"]}" data-durum="{status}"' in page
    assert 'data-toplam="17"' in page


def test_plan_belongs_to_selected_term(client):
    _save_plan(client, "ogrenci_01", ["SEC201"], year=2025, term="bahar")
    term_id = next(
        t["id"] for t in client.get("/api/terms").json() if (t["yil"], t["ad"]) == (2025, "bahar")
    )
    assert _inputs(_plan(client, "ogrenci_01"), "checked") == []
    assert _inputs(_plan(client, "ogrenci_01", donem_id=term_id), "checked") == ["SEC201"]


def test_passed_course_inside_draft_can_still_be_removed(client):
    _save_plan(client, "ogrenci_01", ["BIL101"])
    text = _plan(client, "ogrenci_01")
    assert _inputs(text, "checked") == ["BIL101"]
    assert "BIL101" not in _inputs(text, "disabled")


def test_live_summary_matches_all_rule_scenarios_without_saving(client):
    data = json.loads(seed.DATA_PATH.read_text(encoding="utf-8"))
    term_id = client.get("/api/terms").json()[-1]["id"]
    for case in data["test_senaryolari"]:
        params = {
            "ogrenci_id": _student_id(client, case["ogrenci_takma_ad"]),
            "donem_id": term_id,
            "ders": case["secilen_dersler"],
        }
        text = client.get("/plan/ozet", params=params).text
        expected = "evet" if case["beklenen_gecerli"] else "hayir"
        assert f'data-gecerli="{expected}"' in text, case["test_id"]
        if not case["beklenen_gecerli"]:
            assert "Düzeltilmesi gereken" in text, case["test_id"]
    assert client.get("/api/plans").json() == []


def test_plan_unknown_student_or_term_is_404(client):
    sid = _student_id(client, "ogrenci_01")
    assert client.get("/plan", params={"ogrenci_id": 9999}).status_code == 404
    resp = client.get("/plan", params={"ogrenci_id": sid, "donem_id": 9999})
    assert resp.status_code == 404 and "Dönem bulunamadı" in resp.text
    assert client.get("/plan/ozet", params={"ogrenci_id": sid, "donem_id": 9999}).status_code == 404


def test_screens_are_not_cached(client):
    for path in ("/pano", "/gecmis", "/plan"):
        assert client.get(path).headers["cache-control"] == "no-store"
