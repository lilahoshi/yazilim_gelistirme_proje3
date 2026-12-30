"""P3-12 — 2. hafta entegrasyon testleri: temiz veri tabanı + seed + API + ekranlar + kurallar."""

import json
from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.db import seed
from app.db.database import enable_foreign_keys, get_db
from app.main import app

SYNTHETIC = json.loads(seed.DATA_PATH.read_text(encoding="utf-8"))


@pytest.fixture
def open_app(tmp_path, monkeypatch):
    """Her `with open_app()` aynı veri tabanı dosyasına yeni bağlantı açar (uygulamayı yeniden başlatmak gibi)."""

    @contextmanager
    def _open():
        engine = create_engine(
            f"sqlite:///{tmp_path / 'entegrasyon.db'}", connect_args={"check_same_thread": False}
        )
        event.listen(engine, "connect", enable_foreign_keys)
        session_factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        monkeypatch.setattr(seed, "engine", engine)
        monkeypatch.setattr(seed, "SessionLocal", session_factory)

        def _get_db():
            with session_factory() as db:
                yield db

        app.dependency_overrides[get_db] = _get_db
        try:
            yield TestClient(app)
        finally:
            app.dependency_overrides.clear()
            engine.dispose()

    return _open


def test_seed_is_visible_through_api_and_dashboard(open_app):
    """Örnek: seed ile yüklenen öğrenci hem API'de hem panoda aynı bilgiyle görünür."""
    with open_app() as client:
        seed.run_seed()
        student = client.get("/api/students").json()[0]
        page = client.get("/pano", params={"ogrenci_id": student["id"]}).text

    assert student["takma_ad"] == "ogrenci_01"
    assert student["takma_ad"] in page
    assert student["hedef"] in page


# --- Yardımcılar -----------------------------------------------------------


@pytest.fixture
def client(open_app):
    """Seed yüklenmiş temiz veri tabanı."""
    with open_app() as test_client:
        seed.run_seed()
        yield test_client


def _student_id(client, alias):
    return next(s["id"] for s in client.get("/api/students").json() if s["takma_ad"] == alias)


def _course_id(client, code):
    return next(c["id"] for c in client.get("/api/courses").json() if c["kod"] == code)


def _term_id(client, year=2026, name="guz"):
    terms = client.get("/api/terms").json()
    return next(t["id"] for t in terms if (t["yil"], t["ad"]) == (year, name))


def _page(client, path, **params):
    resp = client.get(path, params=params)
    assert resp.status_code == 200, resp.text
    return resp.text


def _validate(client, student_id, codes):
    resp = client.post(
        "/api/plans/validate",
        json={"ogrenci_id": student_id, "donem_id": _term_id(client), "ders_kodlari": codes},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def _create(client, path, **body):
    resp = client.post(path, json=body)
    assert resp.status_code == 201, resp.text
    return resp.json()


# --- E-02..E-04: veri tabanı, seed ve kalıcılık -----------------------------


def test_reseeding_does_not_duplicate_or_overwrite(open_app):
    with open_app() as client:
        seed.run_seed()
        student = _student_id(client, "ogrenci_01")
        client.put(f"/api/students/{student}", json={"seviye": 4})
        paths = ("/api/students", "/api/courses", "/api/terms", f"/api/students/{student}/records")
        before = [client.get(p).json() for p in paths]
        seed.run_seed()
        assert [client.get(p).json() for p in paths] == before


def test_ac01_saved_plan_survives_restart(open_app):
    codes = ["BIL201", "BIL202", "BIL204"]
    with open_app() as client:
        seed.run_seed()
        student, term = _student_id(client, "ogrenci_01"), _term_id(client)
        plan = _create(
            client,
            "/api/plans",
            ogrenci_id=student,
            donem_id=term,
            durum="kaydedildi",
            ders_kodlari=codes,
        )

    with open_app() as client:
        assert client.get(f"/api/plans/{plan['id']}").json() == plan
        page = _page(client, "/plan", ogrenci_id=student, donem_id=term)
        history = _page(client, "/gecmis", ogrenci_id=student, durum="planlandi")
    assert 'data-durum="kaydedildi"' in page
    assert page.count(" checked>") == len(codes)
    assert all(f'value="{code}" autocomplete="off" checked' in page for code in codes)
    assert all(code in history for code in codes)


def test_deleting_student_removes_their_data_but_not_used_course(client):
    student, term = _student_id(client, "ogrenci_01"), _term_id(client)
    plan = _create(
        client, "/api/plans", ogrenci_id=student, donem_id=term, ders_kodlari=["BIL204"]
    )
    course = _course_id(client, "BIL204")
    assert client.delete(f"/api/courses/{course}").status_code == 409

    assert client.delete(f"/api/students/{student}").status_code == 204
    assert client.get(f"/api/plans/{plan['id']}").status_code == 404
    assert client.get("/pano", params={"ogrenci_id": student}).status_code == 404
    assert client.delete(f"/api/courses/{course}").status_code == 204


# --- E-05..E-08: CRUD değişiklikleri ekranlara yansıyor ---------------------


def test_student_crud_reaches_dashboard(client):
    student = _create(client, "/api/students", takma_ad="ogrenci_99", seviye=1, hedef="Oyun")["id"]
    assert "Oyun" in _page(client, "/pano", ogrenci_id=student)
    assert client.put(f"/api/students/{student}", json={"hedef": "Robotik"}).status_code == 200
    page = _page(client, "/pano", ogrenci_id=student)
    assert "Robotik" in page and "Oyun" not in page
    assert client.delete(f"/api/students/{student}").status_code == 204
    assert client.get("/pano", params={"ogrenci_id": student}).status_code == 404


def test_course_crud_reaches_plan_page(client):
    course = _create(client, "/api/courses", kod="SEC299", ad="Deneme Dersi", akts=3)["id"]
    assert "Deneme Dersi" in _page(client, "/plan")
    assert client.put(f"/api/courses/{course}", json={"ad": "Yeni Ders Adı"}).status_code == 200
    page = _page(client, "/plan")
    assert "Yeni Ders Adı" in page and "Deneme Dersi" not in page
    assert client.delete(f"/api/courses/{course}").status_code == 204
    assert "SEC299" not in _page(client, "/plan")


def test_term_crud_reaches_plan_page(client):
    term = _create(client, "/api/terms", yil=2027, ad="bahar", max_akts=20)["id"]
    assert "0</strong> / 20 AKTS" in _page(client, "/plan", donem_id=term)
    assert client.put(f"/api/terms/{term}", json={"max_akts": 25}).status_code == 200
    assert "0</strong> / 25 AKTS" in _page(client, "/plan", donem_id=term)
    assert client.delete(f"/api/terms/{term}").status_code == 204
    assert client.get("/plan", params={"donem_id": term}).status_code == 404


def test_record_crud_changes_history_and_prerequisite_result(client):
    """Kayıt → kural motoru → ekran zinciri: ön koşul geçilince açılır, kayıt silinince kapanır."""
    student = _student_id(client, "ogrenci_02")
    records = f"/api/students/{student}/records"
    assert _validate(client, student, ["BIL201"])["rule_codes"] == ["K-02"]

    record = _create(
        client, records, ders_kodu="BIL101", donem_id=_term_id(client, 2025), durum="devam_ediyor"
    )["id"]
    assert _validate(client, student, ["BIL201"])["rule_codes"] == ["K-02"]

    done = client.put(f"{records}/{record}", json={"durum": "tamamlandi", "sonuc": "gecti"})
    assert done.status_code == 200
    assert _validate(client, student, ["BIL201"])["valid"] is True
    assert "BIL101" in _page(client, "/gecmis", ogrenci_id=student, durum="tamamlandi")

    assert client.delete(f"{records}/{record}").status_code == 204
    assert _validate(client, student, ["BIL201"])["rule_codes"] == ["K-02"]


# --- E-09..E-11: kural sonuçları API, ekran ve kayıtta aynı ------------------


@pytest.mark.parametrize("case", SYNTHETIC["test_senaryolari"], ids=lambda c: c["test_id"])
def test_rule_scenarios_agree_in_api_screen_and_save(client, case):
    student, term = _student_id(client, case["ogrenci_takma_ad"]), _term_id(client)
    codes, valid = case["secilen_dersler"], case["beklenen_gecerli"]

    result = _validate(client, student, codes)
    assert (result["valid"], result["rule_codes"]) == (valid, case["beklenen_kurallar"])

    summary = _page(client, "/plan/ozet", ogrenci_id=student, donem_id=term, ders=codes)
    assert f'data-gecerli="{"evet" if valid else "hayir"}"' in summary
    assert all(warning in summary for warning in result["warnings"])

    saved = client.post(
        "/api/plans",
        json={
            "ogrenci_id": student,
            "donem_id": term,
            "durum": "kaydedildi",
            "ders_kodlari": codes,
        },
    )
    assert saved.status_code == (201 if valid else 422)
    assert len(client.get("/api/plans").json()) == (1 if valid else 0)


def test_ac03_message_has_total_and_limit(client):
    student = _student_id(client, "ogrenci_03")
    result = _validate(client, student, ["BIL301", "BIL302", "BIL305", "BIL308", "BIL204", "SEC201"])
    assert (result["total_ects"], result["max_ects"]) == (33, 30)
    assert "33/30" in result["warnings"][0]


def test_saved_plan_is_rechecked_when_term_limit_drops(client):
    student, term = _student_id(client, "ogrenci_01"), _term_id(client)
    _create(
        client,
        "/api/plans",
        ogrenci_id=student,
        donem_id=term,
        durum="kaydedildi",
        ders_kodlari=["BIL202", "BIL204"],
    )
    assert client.put(f"/api/terms/{term}", json={"max_akts": 10}).status_code == 200
    page = _page(client, "/pano", ogrenci_id=student)
    assert "11/10" in page and "1 AKTS fazla" in page


# --- Bilinen hatalar (docs/P3-12_ERKEN_ENTEGRASYON_TEST_RAPORU.md) ------------------
# strict=True: hata düzelince test "XPASS" ile kırılır; o zaman xfail işareti silinmelidir.


def _known_bug(code, reason):
    return pytest.mark.xfail(strict=True, reason=f"{code}: {reason}")


@_known_bug("H-01", "Türkçe yazılan başarısız sonuç 'geçti' sayılıyor")
@pytest.mark.parametrize("result", ["kaldı", "Başarısız"])
def test_h01_turkish_failing_result_does_not_unlock_prerequisite(client, result):
    student = _student_id(client, "ogrenci_02")
    _create(
        client,
        f"/api/students/{student}/records",
        ders_kodu="BIL101",
        durum="tamamlandi",
        sonuc=result,
    )
    assert _validate(client, student, ["BIL201"])["rule_codes"] == ["K-02"]


@_known_bug("H-02", "SQLite sınırını aşan kimlik işlenmemiş OverflowError üretiyor")
@pytest.mark.parametrize("path", ["/api/students/{id}", "/pano?ogrenci_id={id}"])
def test_h02_huge_id_is_client_error(client, path):
    assert client.get(path.format(id=10**20)).status_code in (404, 422)


@_known_bug("H-03", "zaman_dilimi normalleştirilmediği için çakışma kaçıyor")
def test_h03_same_slot_in_other_spelling_conflicts(client):
    # Biçimi reddetmek (422) de geçerli bir çözümdür.
    resp = client.post(
        "/api/courses", json={"kod": "SEC299", "ad": "Deneme", "akts": 3, "zaman_dilimi": "pzt-13:00"}
    )
    if resp.status_code != 422:
        student = _student_id(client, "ogrenci_01")
        assert _validate(client, student, ["BIL201", "SEC299"])["rule_codes"] == ["K-04"]


@_known_bug("H-04", "AI servisi son dönemi eklenme sırasına göre seçiyor, ekranlar takvime göre")
def test_h04_ai_and_screens_use_same_latest_term(client):
    latest = _create(client, "/api/terms", yil=2027, ad="yaz")["id"]
    _create(client, "/api/terms", yil=2027, ad="guz")
    student = _student_id(client, "ogrenci_02")
    assert "2027-2028 Yaz" in _page(client, "/pano", ogrenci_id=student)
    assert client.post("/api/ai/recommend", json={"ogrenci_id": student}).status_code == 200
    plans = client.get("/api/plans", params={"ogrenci_id": student}).json()
    assert [p["donem_id"] for p in plans] == [latest]


@_known_bug("H-05", "döngüsel ön koşul kabul ediliyor, iki ders de alınamaz oluyor")
def test_h05_circular_prerequisite_is_rejected(client):
    course = _course_id(client, "BIL101")  # BIL201'in ön koşulu zaten BIL101
    resp = client.put(f"/api/courses/{course}", json={"onkosullar": ["BIL201"]})
    assert resp.status_code in (409, 422)


@_known_bug("H-06", "zorunlu alana null gönderilince 422 yerine yanıltıcı 409 dönüyor")
def test_h06_null_required_field_is_validation_error(client):
    resp = client.put(f"/api/courses/{_course_id(client, 'BIL101')}", json={"akts": None})
    assert resp.status_code == 422
