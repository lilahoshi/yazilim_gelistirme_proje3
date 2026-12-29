"""
P3-08 — Öğrenci, Ders, Dönem, Akademik Geçmiş ve Dönem Planı CRUD API Testleri
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.db.database import Base, enable_foreign_keys, get_db
from app.main import app

DATA_PATH = Path(__file__).resolve().parent.parent / "docs" / "data" / "sentetik_test_verisi.json"
FORBIDDEN_KEYS = {
    "ad_soyad",
    "tc_no",
    "eposta",
    "email",
    "telefon",
    "ogrenci_no",
    "ai_api_key",
    "database_url",
}


def _make_client(db_path: Path):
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
    return TestClient(app), engine


@pytest.fixture
def api_env(tmp_path: Path):
    db_path = tmp_path / "test_proje3.db"
    client, engine = _make_client(db_path)
    try:
        yield client, db_path
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def _assert_no_sensitive_keys(payload: object) -> None:
    if isinstance(payload, dict):
        for k, v in payload.items():
            assert k.lower() not in FORBIDDEN_KEYS, f"Yasaklı alan API yanıtında bulundu: {k}"
            _assert_no_sensitive_keys(v)
    elif isinstance(payload, list):
        for item in payload:
            _assert_no_sensitive_keys(item)


def _load_synthetic_via_api(client: TestClient) -> dict[str, dict]:
    with DATA_PATH.open(encoding="utf-8") as f:
        data = json.load(f)

    terms_by_id: dict[int, dict] = {}
    for term in data["donemler"]:
        resp = client.post(
            "/api/terms",
            json={
                "yil": term["yil"],
                "ad": term["ad"],
                "max_akts": data["varsayilan_kurallar"]["max_akts_donem"],
            },
        )
        assert resp.status_code == 201, resp.text
        terms_by_id[term["id"]] = resp.json()

    # Ön koşul sırası garanti olsun diye iki aşamalı ekleme: önce dersler, sonra ön koşullar
    courses_by_code: dict[str, dict] = {}
    for course in data["dersler"]:
        resp = client.post(
            "/api/courses",
            json={
                "kod": course["kod"],
                "ad": course["ad"],
                "akts": course["akts"],
                "zaman_dilimi": course["zaman_dilimi"],
            },
        )
        assert resp.status_code == 201, resp.text
        courses_by_code[course["kod"]] = resp.json()

    for course in data["dersler"]:
        if course.get("onkosul"):
            cid = courses_by_code[course["kod"]]["id"]
            resp = client.put(f"/api/courses/{cid}", json={"onkosul": course["onkosul"]})
            assert resp.status_code == 200, resp.text
            courses_by_code[course["kod"]] = resp.json()

    students_by_alias: dict[str, dict] = {}
    for student in data["ogrenciler"]:
        resp = client.post(
            "/api/students",
            json={
                "takma_ad": student["takma_ad"],
                "seviye": student["seviye"],
                "hedef": student["hedef"],
            },
        )
        assert resp.status_code == 201, resp.text
        students_by_alias[student["takma_ad"]] = resp.json()

    for rec in data["ders_kayitlari"]:
        sid = students_by_alias[rec["ogrenci_takma_ad"]]["id"]
        payload = {
            "ders_kodu": rec["ders_kodu"],
            "durum": rec["durum"],
            "sonuc": rec["sonuc"],
        }
        if rec.get("donem_id") is not None:
            payload["donem_id"] = terms_by_id[rec["donem_id"]]["id"]
        resp = client.post(
            f"/api/students/{sid}/records",
            json=payload,
        )
        assert resp.status_code == 201, resp.text

    return {
        "data": data,
        "terms_by_id": terms_by_id,
        "courses_by_code": courses_by_code,
        "students_by_alias": students_by_alias,
    }


def test_api_status_has_no_secrets(api_env):
    client, _ = api_env
    resp = client.get("/api/status")
    assert resp.status_code == 200
    body = resp.json()
    assert body["module"] == "proje3-api"
    assert body["status"] == "ready"
    _assert_no_sensitive_keys(body)


def test_student_crud_goal_update_and_pii_rejection(api_env):
    client, _ = api_env

    # Gerçek kişisel veri alanları reddedilmeli (NFR-03)
    for pii_field in ("ad_soyad", "tc_no", "eposta", "telefon"):
        bad = client.post(
            "/api/students",
            json={"takma_ad": "ogrenci_x", "seviye": 1, pii_field: "ornek"},
        )
        assert bad.status_code == 422

    # E-posta benzeri takma_ad reddedilmeli
    bad_email = client.post(
        "/api/students",
        json={"takma_ad": "ogrenci@ornek.edu", "seviye": 1},
    )
    assert bad_email.status_code == 422

    # Oluşturma ("2. Sınıf" -> 2 normalizasyonu)
    created = client.post(
        "/api/students",
        json={"takma_ad": "ogrenci_01", "seviye": "2. Sınıf", "hedef": "Veri Bilimi"},
    )
    assert created.status_code == 201
    student = created.json()
    assert student["seviye"] == 2
    assert student["hedef"] == "Veri Bilimi"
    assert len(student["hedefler"]) == 1
    _assert_no_sensitive_keys(student)

    # Mükerrer takma_ad -> 409
    dup = client.post("/api/students", json={"takma_ad": "ogrenci_01", "seviye": 2})
    assert dup.status_code == 409

    # Güncelleme -> eski hedef pasif, yeni hedef aktif
    updated = client.put(
        f"/api/students/{student['id']}",
        json={"seviye": 3, "hedef": "Yapay Zeka ve MLOps"},
    )
    assert updated.status_code == 200
    body = updated.json()
    assert body["seviye"] == 3
    assert body["hedef"] == "Yapay Zeka ve MLOps"
    assert sum(1 for g in body["hedefler"] if g["aktif"]) == 1
    assert len(body["hedefler"]) == 2

    # Listeleme ve getirme
    assert len(client.get("/api/students").json()) == 1
    assert client.get(f"/api/students/{student['id']}").status_code == 200

    # Silme
    assert client.delete(f"/api/students/{student['id']}").status_code == 204
    assert client.get(f"/api/students/{student['id']}").status_code == 404


def test_course_crud_prerequisites_and_delete_protection(api_env):
    client, _ = api_env

    c1 = client.post(
        "/api/courses",
        json={"kod": "bil101", "ad": "Programlamaya Giriş", "akts": 6, "zaman_dilimi": "PZT-09:00"},
    )
    assert c1.status_code == 201
    assert c1.json()["kod"] == "BIL101"

    c2 = client.post(
        "/api/courses",
        json={"kod": "MAT101", "ad": "Matematik I", "akts": 6, "zaman_dilimi": "SAL-09:00"},
    )
    assert c2.status_code == 201

    # Kendi kendini ön koşul alamaz
    self_prereq = client.post(
        "/api/courses",
        json={"kod": "BIL200", "ad": "Hatalı Ders", "akts": 5, "onkosul": "BIL200"},
    )
    assert self_prereq.status_code == 422

    # Katalogda olmayan ön koşul reddedilir
    unknown_prereq = client.post(
        "/api/courses",
        json={"kod": "BIL200", "ad": "Hatalı Ders", "akts": 5, "onkosul": "YOK999"},
    )
    assert unknown_prereq.status_code == 422

    # Çoklu ön koşul (DersOnkosul)
    c3 = client.post(
        "/api/courses",
        json={
            "kod": "BIL310",
            "ad": "İleri Algoritmalar",
            "akts": 6,
            "zaman_dilimi": "CAR-13:00",
            "onkosullar": ["BIL101", "MAT101"],
        },
    )
    assert c3.status_code == 201
    assert c3.json()["onkosullar"] == ["BIL101", "MAT101"]
    assert c3.json()["onkosul"] == "BIL101"

    # Ön koşul olarak kullanılan BIL101 silinemez -> 409
    blocked = client.delete(f"/api/courses/{c1.json()['id']}")
    assert blocked.status_code == 409

    # Bağımlı ders silinip ardından BIL101 silinebilir
    assert client.delete(f"/api/courses/{c3.json()['id']}").status_code == 204
    assert client.delete(f"/api/courses/{c1.json()['id']}").status_code == 204


def test_term_crud_normalization_and_uniqueness(api_env):
    client, _ = api_env

    t1 = client.post("/api/terms", json={"yil": "2026-2027", "ad": "Güz", "max_akts": 30})
    assert t1.status_code == 201
    term = t1.json()
    assert term["yil"] == 2026
    assert term["ad"] == "guz"

    # Mükerrer (yil, ad) -> 409
    dup = client.post("/api/terms", json={"yil": 2026, "ad": "guz", "max_akts": 30})
    assert dup.status_code == 409

    updated = client.put(f"/api/terms/{term['id']}", json={"max_akts": 32})
    assert updated.status_code == 200
    assert updated.json()["max_akts"] == 32

    assert client.delete(f"/api/terms/{term['id']}").status_code == 204


def test_enrollment_crud_and_completed_ects(api_env):
    client, _ = api_env

    s = client.post("/api/students", json={"takma_ad": "ogrenci_hist", "seviye": 2}).json()
    client.post("/api/courses", json={"kod": "BIL101", "ad": "Prog", "akts": 6})
    client.post("/api/courses", json={"kod": "MAT101", "ad": "Mat", "akts": 6})

    r1 = client.post(
        f"/api/students/{s['id']}/records",
        json={"ders_kodu": "BIL101", "durum": "tamamlandi", "sonuc": "gecti"},
    )
    assert r1.status_code == 201

    # NULL donem_id ile mükerrer ders kaydı -> 409
    dup = client.post(
        f"/api/students/{s['id']}/records",
        json={"ders_kodu": "BIL101", "durum": "tamamlandi", "sonuc": "gecti"},
    )
    assert dup.status_code == 409

    r2 = client.post(
        f"/api/students/{s['id']}/records",
        json={"ders_kodu": "MAT101", "durum": "basarisiz", "sonuc": "kaldi"},
    )
    assert r2.status_code == 201

    history = client.get(f"/api/students/{s['id']}/records").json()
    assert history["tamamlanan_ders_kodlari"] == ["BIL101"]
    assert history["tamamlanan_akts"] == 6
    assert len(history["kayitlar"]) == 2
    _assert_no_sensitive_keys(history)

    # Güncelleme: MAT101 geçildi -> tamamlanan AKTS 12 olur
    upd = client.put(
        f"/api/students/{s['id']}/records/{r2.json()['id']}",
        json={"durum": "tamamlandi", "sonuc": "gecti"},
    )
    assert upd.status_code == 200
    history2 = client.get(f"/api/students/{s['id']}/records").json()
    assert history2["tamamlanan_ders_kodlari"] == ["BIL101", "MAT101"]
    assert history2["tamamlanan_akts"] == 12

    assert client.delete(f"/api/students/{s['id']}/records/{r2.json()['id']}").status_code == 204


def test_plan_crud_and_sqlite_persistence_ac01(api_env):
    client, db_path = api_env
    loaded = _load_synthetic_via_api(client)
    student_id = loaded["students_by_alias"]["ogrenci_01"]["id"]
    term_id = loaded["terms_by_id"][2]["id"]

    # Geçerli planı kaydet (AC-01)
    created = client.post(
        "/api/plans",
        json={
            "ogrenci_id": student_id,
            "donem_id": term_id,
            "durum": "kaydedildi",
            "ders_kodlari": ["BIL201", "BIL202", "BIL204"],
        },
    )
    assert created.status_code == 201, created.text
    plan = created.json()
    assert plan["toplam_akts"] == 17
    assert plan["validation"]["valid"] is True
    _assert_no_sensitive_keys(plan)

    # Tamamen yeni engine + session + TestClient ile aynı SQLite dosyasından oku
    app.dependency_overrides.clear()
    new_client, new_engine = _make_client(db_path)
    try:
        fetched = new_client.get(f"/api/plans/{plan['id']}")
        assert fetched.status_code == 200
        body = fetched.json()
        assert body["ders_kodlari"] == ["BIL201", "BIL202", "BIL204"]
        assert body["durum"] == "kaydedildi"
        assert body["validation"]["valid"] is True

        listed = new_client.get(f"/api/plans?ogrenci_id={student_id}&donem_id={term_id}")
        assert listed.status_code == 200
        assert len(listed.json()) == 1

        # Güncelle ve sil
        updated = new_client.put(
            f"/api/plans/{plan['id']}",
            json={"ders_kodlari": ["BIL201", "BIL204"]},
        )
        assert updated.status_code == 200
        assert updated.json()["toplam_akts"] == 11

        assert new_client.delete(f"/api/plans/{plan['id']}").status_code == 204
        assert new_client.get(f"/api/plans/{plan['id']}").status_code == 404
    finally:
        app.dependency_overrides.clear()
        new_engine.dispose()


def test_all_synthetic_scenarios_t01_to_t08_via_api(api_env):
    client, _ = api_env
    loaded = _load_synthetic_via_api(client)
    data = loaded["data"]
    term_id = loaded["terms_by_id"][2]["id"]

    assert len(data["test_senaryolari"]) == 8
    for scenario in data["test_senaryolari"]:
        sid = loaded["students_by_alias"][scenario["ogrenci_takma_ad"]]["id"]
        resp = client.post(
            "/api/plans/validate",
            json={
                "ogrenci_id": sid,
                "donem_id": term_id,
                "ders_kodlari": scenario["secilen_dersler"],
            },
        )
        assert resp.status_code == 200, resp.text
        res = resp.json()
        assert res["valid"] == scenario["beklenen_gecerli"], (
            f"{scenario['test_id']} başarısız: {res}"
        )
        assert sorted(res["rule_codes"]) == sorted(scenario["beklenen_kurallar"]), (
            f"{scenario['test_id']} kural uyuşmazlığı: {res}"
        )
        _assert_no_sensitive_keys(res)


def test_plan_rule_enforcement_draft_vs_saved(api_env):
    client, _ = api_env
    loaded = _load_synthetic_via_api(client)
    s1 = loaded["students_by_alias"]["ogrenci_01"]["id"]
    s2 = loaded["students_by_alias"]["ogrenci_02"]["id"]
    term_id = loaded["terms_by_id"][2]["id"]

    # K-01 (bilinmeyen ders) ve K-05 (mükerrer ders) taslakta bile 422
    k01 = client.post(
        "/api/plans",
        json={"ogrenci_id": s1, "donem_id": term_id, "durum": "taslak", "ders_kodlari": ["BIL999"]},
    )
    assert k01.status_code == 422
    assert "K-01" in k01.json()["detail"]["validation"]["rule_codes"]

    k05 = client.post(
        "/api/plans",
        json={
            "ogrenci_id": s1,
            "donem_id": term_id,
            "durum": "taslak",
            "ders_kodlari": ["BIL201", "BIL201"],
        },
    )
    assert k05.status_code == 422
    assert "K-05" in k05.json()["detail"]["validation"]["rule_codes"]

    # K-02 ihlali kaydedildi durumunda engellenir (422)
    k02 = client.post(
        "/api/plans",
        json={
            "ogrenci_id": s2,
            "donem_id": term_id,
            "durum": "kaydedildi",
            "ders_kodlari": ["BIL201"],
        },
    )
    assert k02.status_code == 422
    assert "K-02" in k02.json()["detail"]["validation"]["rule_codes"]

    # K-04 çakışması taslak olarak kaydedilebilir, ancak uyarılar döner
    draft = client.post(
        "/api/plans",
        json={
            "ogrenci_id": s1,
            "donem_id": term_id,
            "durum": "taslak",
            "ders_kodlari": ["BIL202", "SEC201"],
        },
    )
    assert draft.status_code == 201
    draft_body = draft.json()
    assert draft_body["validation"]["valid"] is False
    assert "K-04" in draft_body["validation"]["rule_codes"]

    # Aynı çakışmalı taslak kaydedildi durumuna alınamaz (422)
    promote = client.put(f"/api/plans/{draft_body['id']}", json={"durum": "kaydedildi"})
    assert promote.status_code == 422
    assert "K-04" in promote.json()["detail"]["validation"]["rule_codes"]


def test_api_uses_p307_shared_orm_metadata(api_env):
    client, db_path = api_env
    # API ilk isteği çalıştırdığında P3-07'nin 10 tablolu Base.metadata şeması oluşmalı
    assert client.get("/api/students").status_code == 200
    assert len(Base.metadata.tables) == 10
    from sqlalchemy import inspect

    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    try:
        table_names = set(inspect(engine).get_table_names())
        assert set(Base.metadata.tables.keys()).issubset(table_names)
    finally:
        engine.dispose()
