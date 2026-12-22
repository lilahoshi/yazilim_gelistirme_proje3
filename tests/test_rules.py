from app.rules.validator import validate_term_plan

SAMPLE_CATALOG = {
    "BIL101": {"ad": "Programlamaya Giriş", "akts": 6, "onkosul": None},
    "BIL201": {"ad": "Veri Yapıları", "akts": 6, "onkosul": "BIL101"},
    "BIL301": {"ad": "Algoritmalar", "akts": 25, "onkosul": "BIL201"},
}


def test_unmet_prerequisite_flagged():
    res = validate_term_plan(["BIL201"], completed_course_codes=set(), course_catalog=SAMPLE_CATALOG)
    assert not res.valid
    assert any("ön koşul" in w for w in res.warnings)


def test_ects_limit_flagged():
    res = validate_term_plan(
        ["BIL201", "BIL301"],
        completed_course_codes={"BIL101", "BIL201"},
        course_catalog=SAMPLE_CATALOG,
        max_ects=30,
    )
    assert not res.valid
    assert any("AKTS" in w for w in res.warnings)
