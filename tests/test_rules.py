"""
P3-10 — Deterministik Akademik Kural Motoru Birim Testleri (K-01 – K-06 ve T-01 – T-08)
"""

import json
from pathlib import Path

from app.rules.validator import get_completed_course_codes, validate_term_plan

DATA_PATH = Path(__file__).resolve().parent.parent / "docs" / "data" / "sentetik_test_verisi.json"

SAMPLE_CATALOG = {
    "BIL101": {"ad": "Programlamaya Giriş", "akts": 6, "onkosul": None, "zaman_dilimi": "PZT-09:00"},
    "MAT101": {"ad": "Matematik I", "akts": 6, "onkosul": None, "zaman_dilimi": "SAL-09:00"},
    "BIL201": {"ad": "Veri Yapıları", "akts": 6, "onkosul": "BIL101", "zaman_dilimi": "PZT-13:00"},
    "BIL301": {"ad": "Algoritmalar", "akts": 25, "onkosul": "BIL201", "zaman_dilimi": "CAR-13:00"},
    "BIL410": {
        "ad": "İleri Veri Bilimi",
        "akts": 6,
        "onkosullar": ["BIL201", "MAT101"],
        "zaman_dilimi": "PER-15:00",
    },
}


def _load_synthetic_data() -> dict:
    with DATA_PATH.open(encoding="utf-8") as f:
        return json.load(f)


def test_unmet_prerequisite_flagged():
    res = validate_term_plan(["BIL201"], completed_course_codes=set(), course_catalog=SAMPLE_CATALOG)
    assert not res.valid
    assert "K-02" in res.rule_codes
    assert any("ön koşul" in w for w in res.warnings)


def test_ects_limit_flagged():
    res = validate_term_plan(
        ["BIL201", "BIL301"],
        completed_course_codes={"BIL101", "BIL201"},
        course_catalog=SAMPLE_CATALOG,
        max_ects=30,
    )
    assert not res.valid
    assert "K-03" in res.rule_codes
    assert res.total_ects == 31
    assert any("AKTS" in w for w in res.warnings)


def test_exact_ects_boundary_is_valid():
    catalog = {
        "D1": {"ad": "Ders 1", "akts": 15, "onkosul": None, "zaman_dilimi": "PZT-09:00"},
        "D2": {"ad": "Ders 2", "akts": 15, "onkosul": None, "zaman_dilimi": "SAL-09:00"},
    }
    res = validate_term_plan(["D1", "D2"], completed_course_codes=set(), course_catalog=catalog, max_ects=30)
    assert res.valid
    assert res.total_ects == 30
    assert res.warnings == []


def test_multiple_prerequisites_dersonkosul_support():
    # Sadece BIL201 tamamlanmış, MAT101 eksik -> K-02 tetiklenmeli
    res_missing = validate_term_plan(
        ["BIL410"],
        completed_course_codes={"BIL201"},
        course_catalog=SAMPLE_CATALOG,
    )
    assert not res_missing.valid
    assert res_missing.rule_codes == ["K-02"]
    assert any("MAT101" in w for w in res_missing.warnings)

    # Her iki ön koşul da tamamlanmış -> geçerli
    res_ok = validate_term_plan(
        ["BIL410"],
        completed_course_codes={"BIL201", "MAT101"},
        course_catalog=SAMPLE_CATALOG,
    )
    assert res_ok.valid
    assert res_ok.warnings == []


def test_parametric_max_ects_override():
    res = validate_term_plan(
        ["BIL101", "MAT101"],
        completed_course_codes=set(),
        course_catalog=SAMPLE_CATALOG,
        max_ects=10,
    )
    assert not res.valid
    assert res.rule_codes == ["K-03"]
    assert res.total_ects == 12
    assert res.max_ects == 10


def test_duplicate_does_not_double_count_ects():
    res = validate_term_plan(
        ["BIL101", "BIL101"],
        completed_course_codes=set(),
        course_catalog=SAMPLE_CATALOG,
        max_ects=10,
    )
    assert not res.valid
    assert res.rule_codes == ["K-05"]
    assert res.total_ects == 6


def test_multiple_simultaneous_violations_collected():
    # BIL999 (K-01), BIL201 eksik ön koşul (K-02), BIL101 mükerrer (K-05) ve zaten geçilmiş (K-06)
    res = validate_term_plan(
        ["BIL999", "BIL201", "BIL101", "BIL101"],
        completed_course_codes={"BIL101"},
        course_catalog={
            "BIL101": {"ad": "Programlama", "akts": 6, "onkosul": None, "zaman_dilimi": "PZT-09:00"},
            "BIL201": {"ad": "Veri Yapıları", "akts": 6, "onkosul": "MAT101", "zaman_dilimi": "PZT-09:00"},
        },
        max_ects=10,
    )
    assert not res.valid
    for expected in ("K-01", "K-02", "K-03", "K-04", "K-05", "K-06"):
        assert expected in res.rule_codes


def test_all_synthetic_scenarios_t01_to_t08():
    """docs/data/sentetik_test_verisi.json içindeki T-01 – T-08 senaryolarının tamamını doğrular."""
    data = _load_synthetic_data()
    catalog = {d["kod"]: d for d in data["dersler"]}
    max_ects = int(data["varsayilan_kurallar"]["max_akts_donem"])

    assert len(data["test_senaryolari"]) == 8

    for scenario in data["test_senaryolari"]:
        student_id = scenario["ogrenci_takma_ad"]
        student_records = [r for r in data["ders_kayitlari"] if r["ogrenci_takma_ad"] == student_id]
        completed = get_completed_course_codes(student_records)

        res = validate_term_plan(
            selected_course_codes=scenario["secilen_dersler"],
            completed_course_codes=completed,
            course_catalog=catalog,
            max_ects=max_ects,
        )

        assert res.valid == scenario["beklenen_gecerli"], (
            f"{scenario['test_id']} başarısız: beklenen valid={scenario['beklenen_gecerli']}, "
            f"gerçek={res.valid}, uyarılar={res.warnings}"
        )
        assert sorted(res.rule_codes) == sorted(scenario["beklenen_kurallar"]), (
            f"{scenario['test_id']} kural uyuşmazlığı: beklenen={scenario['beklenen_kurallar']}, "
            f"gerçek={res.rule_codes}"
        )


def test_synthetic_records_have_valid_term_ids():
    """Issue #22: Sentetik ders kayıtlarının tamamı geçerli bir donem_id içermelidir."""
    data = _load_synthetic_data()
    valid_term_ids = {t["id"] for t in data["donemler"]}
    assert data["ders_kayitlari"]
    for rec in data["ders_kayitlari"]:
        assert "donem_id" in rec and rec["donem_id"] is not None
        assert rec["donem_id"] in valid_term_ids


def test_completed_courses_rejects_turkish_failing_results_h01():
    """H-01: Türkçe karakterli başarısız sonuçlar ('kaldı', 'Başarısız', 'KALDI') geçti sayılmaz."""
    records = [
        {"ders_kodu": "BIL101", "durum": "tamamlandi", "sonuc": "kaldı"},
        {"ders_kodu": "MAT101", "durum": "tamamlandi", "sonuc": "Başarısız"},
        {"ders_kodu": "BIL102", "durum": "tamamlandı", "sonuc": "KALDI"},
        {"ders_kodu": "BIL201", "durum": "tamamlandi", "sonuc": "BAŞARISIZ"},
        {"ders_kodu": "BIL202", "durum": "tamamlandi", "sonuc": "geçti"},
        {"ders_kodu": "BIL204", "durum": "tamamlandi", "sonuc": "AA"},
    ]
    assert get_completed_course_codes(records) == {"BIL202", "BIL204"}


