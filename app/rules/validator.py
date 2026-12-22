"""
P3-10 — Deterministik Akademik Kural Motoru (İsmail)

Ön koşul ve dönem AKTS yükü doğrulaması AI'dan bağımsız olarak burada çalışır (FR-05, NFR-04).
"""

from dataclasses import dataclass, field


@dataclass
class ValidationResult:
    valid: bool
    warnings: list[str] = field(default_factory=list)


def validate_term_plan(
    selected_course_codes: list[str],
    completed_course_codes: set[str],
    course_catalog: dict[str, dict],
    max_ects: int = 30,
) -> ValidationResult:
    warnings: list[str] = []
    total_ects = 0

    for code in selected_course_codes:
        course = course_catalog.get(code)
        if not course:
            warnings.append(f"Bilinmeyen ders kodu: {code}")
            continue

        total_ects += int(course.get("akts", 0))
        prereq = course.get("onkosul")
        if prereq and prereq not in completed_course_codes:
            warnings.append(f"{code} için ön koşul tamamlanmamış: {prereq}")

    if total_ects > max_ects:
        warnings.append(f"Dönem AKTS sınırı aşıldı: {total_ects}/{max_ects} AKTS")

    return ValidationResult(valid=len(warnings) == 0, warnings=warnings)
