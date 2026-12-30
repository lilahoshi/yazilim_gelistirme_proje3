"""
P3-10 — Deterministik Akademik Kural Motoru (İsmail Korkmaz)

Ön koşul, dönem AKTS yükü, ders saati çakışması, geçerli ders kodu,
mükerrer seçim ve tamamlanmış ders tekrarı doğrulamaları AI'dan tamamen
bağımsız olarak burada çalışır (FR-05, NFR-04, AC-02, AC-03, AC-05).

Tanımlı varsayımsal kurallar (docs/P3-03_AKADEMIK_KURALLAR_VE_SENTETIK_VERI.md):
- K-01: Geçerli ders kodu kontrolü (katalog dışı / halüsinasyon ders engeli)
- K-02: Ön koşul doğrulaması (tekli `onkosul` ve çoklu `onkosullar` / DersOnkosul desteği)
- K-03: Maksimum dönem AKTS yükü kontrolü (`MAX_ECTS_PER_TERM` parametrik)
- K-04: Ders saati çakışması kontrolü (`zaman_dilimi`)
- K-05: Mükerrer ders seçimi kontrolü
- K-06: Daha önce başarıyla tamamlanan dersin tekrar seçimi uyarısı
"""

from __future__ import annotations

import os
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field


def _default_max_ects() -> int:
    try:
        from app.config import settings

        return int(settings.max_ects_per_term)
    except Exception:
        return int(os.getenv("MAX_ECTS_PER_TERM", "30"))


@dataclass(frozen=True)
class RuleViolation:
    """Tek bir deterministik kural ihlalini yapılandırılmış olarak temsil eder."""

    code: str
    message: str
    courses: list[str] = field(default_factory=list)


@dataclass
class ValidationResult:
    """Dönem planı veya AI önerisi için deterministik doğrulama sonucu."""

    valid: bool
    warnings: list[str] = field(default_factory=list)
    violations: list[RuleViolation] = field(default_factory=list)
    total_ects: int = 0
    max_ects: int = 30

    @property
    def rule_codes(self) -> list[str]:
        """Tetiklenen benzersiz kural kodlarını oluş sırasıyla döndürür."""
        seen: set[str] = set()
        ordered: list[str] = []
        for v in self.violations:
            if v.code not in seen:
                seen.add(v.code)
                ordered.append(v.code)
        return ordered


def _extract_prerequisites(course: Mapping[str, object]) -> list[str]:
    """
    Hem tekli (`onkosul: "BIL101"`) hem çoklu (`onkosul: ["BIL101", "MAT101"]`
    veya `onkosullar: [...]`, DersOnkosul uyumlu) ön koşul tanımlarını okur.
    """
    prereqs: list[str] = []

    raw_single = course.get("onkosul")
    if isinstance(raw_single, str) and raw_single.strip():
        prereqs.append(raw_single.strip())
    elif isinstance(raw_single, Iterable) and not isinstance(raw_single, (str, bytes)):
        for item in raw_single:
            if isinstance(item, str) and item.strip():
                prereqs.append(item.strip())

    raw_multi = course.get("onkosullar")
    if isinstance(raw_multi, str) and raw_multi.strip():
        prereqs.append(raw_multi.strip())
    elif isinstance(raw_multi, Iterable) and not isinstance(raw_multi, (str, bytes)):
        for item in raw_multi:
            if isinstance(item, str) and item.strip():
                prereqs.append(item.strip())

    # Sırayı koruyarak tekrarları temizle
    unique_prereqs: list[str] = []
    seen: set[str] = set()
    for code in prereqs:
        if code not in seen:
            seen.add(code)
            unique_prereqs.append(code)
    return unique_prereqs


def _normalize_tr(value: str) -> str:
    """Türkçe karakterleri ASCII küçük harfe indirger (H-01)."""
    return (
        value.strip()
        .replace("İ", "i")
        .replace("I", "ı")
        .lower()
        .translate(str.maketrans("ğüşöçı", "gusoci"))
    )


def get_completed_course_codes(records: Iterable[Mapping[str, object]]) -> set[str]:
    """
    Öğrencinin başarıyla tamamladığı ders kodlarını döndürür.
    Hem P3-03 JSON formatı (`durum="tamamlandi"`, `sonuc="gecti"`) hem de
    P3-04/P3-07 ER formatı (`durum="tamamlandi"`, harf notu veya None) ile uyumludur.
    Türkçe karakter içeren başarısız sonuçları (`kaldı`, `Başarısız` vb.) da yakalar.
    """
    completed: set[str] = set()
    failing_results = {"kaldi", "basarisiz", "ff", "fd", "dz"}
    for rec in records:
        durum = _normalize_tr(str(rec.get("durum", "")))
        sonuc_raw = rec.get("sonuc")
        sonuc = _normalize_tr(str(sonuc_raw)) if sonuc_raw is not None else ""
        if durum == "tamamlandi" and sonuc not in failing_results:
            code = rec.get("ders_kodu") or rec.get("kod")
            if isinstance(code, str) and code.strip():
                completed.add(code.strip())
    return completed


def validate_term_plan(
    selected_course_codes: list[str],
    completed_course_codes: set[str],
    course_catalog: Mapping[str, Mapping[str, object]],
    max_ects: int | None = None,
) -> ValidationResult:
    """
    Seçilen dönem ders planını K-01 – K-06 deterministik kurallarına göre doğrular.
    AI servisine hiçbir şekilde başvurmaz; tüm ihlalleri tek seferde toplar.
    """
    effective_max_ects = _default_max_ects() if max_ects is None else int(max_ects)
    violations: list[RuleViolation] = []
    total_ects = 0

    seen_selected: set[str] = set()
    duplicate_reported: set[str] = set()
    slot_to_courses: dict[str, list[str]] = {}

    for raw_code in selected_course_codes:
        code = raw_code.strip()

        # K-05: Mükerrer ders seçimi
        if code in seen_selected:
            if code not in duplicate_reported:
                violations.append(
                    RuleViolation(
                        code="K-05",
                        message=f"Mükerrer ders seçimi: {code}",
                        courses=[code],
                    )
                )
                duplicate_reported.add(code)
            continue
        seen_selected.add(code)

        # K-01: Geçerli ders kodu kontrolü
        course = course_catalog.get(code)
        if not course:
            violations.append(
                RuleViolation(
                    code="K-01",
                    message=f"Bilinmeyen ders kodu: {code}",
                    courses=[code],
                )
            )
            continue

        total_ects += int(course.get("akts", 0))

        # K-06: Daha önce başarıyla tamamlanan dersin tekrar seçimi
        if code in completed_course_codes:
            violations.append(
                RuleViolation(
                    code="K-06",
                    message=f"Ders daha önce başarıyla tamamlanmış: {code}",
                    courses=[code],
                )
            )

        # K-02: Ön koşul doğrulaması (tekli ve çoklu ön koşul desteği)
        for prereq in _extract_prerequisites(course):
            if prereq not in completed_course_codes:
                violations.append(
                    RuleViolation(
                        code="K-02",
                        message=f"{code} için ön koşul tamamlanmamış: {prereq}",
                        courses=[code, prereq],
                    )
                )

        # K-04 hazırlık: Zaman dilimi takibi
        raw_slot = course.get("zaman_dilimi")
        if isinstance(raw_slot, str) and raw_slot.strip():
            slot = raw_slot.strip()
            slot_to_courses.setdefault(slot, []).append(code)

    # K-04: Ders saati çakışması kontrolü
    for slot, codes in slot_to_courses.items():
        if len(codes) > 1:
            joined = " ve ".join(codes)
            violations.append(
                RuleViolation(
                    code="K-04",
                    message=f"Ders saati çakışması: {joined} ({slot})",
                    courses=list(codes),
                )
            )

    # K-03: Maksimum dönem AKTS sınırı kontrolü
    if total_ects > effective_max_ects:
        violations.append(
            RuleViolation(
                code="K-03",
                message=f"Dönem AKTS sınırı aşıldı: {total_ects}/{effective_max_ects} AKTS",
                courses=list(seen_selected),
            )
        )

    warnings = [v.message for v in violations]
    return ValidationResult(
        valid=len(violations) == 0,
        warnings=warnings,
        violations=violations,
        total_ects=total_ects,
        max_ects=effective_max_ects,
    )
