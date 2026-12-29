"""
P3-08 — Akademik Planlama ve Kural Doğrulama Servis Sınırı (Leyla Kurt)

Veri erişim katmanı (AcademicRepository) ile deterministik akademik kural
motoru (app/rules/validator.py — P3-10) arasındaki temiz servis katmanıdır.
Hiçbir adımda AI servisine başvurulmaz (FR-05, NFR-04).
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.ai.advisor import recommend_courses
from app.api.repository import AcademicRepository, ValidationDomainError
from app.config import settings
from app.rules.validator import (
    ValidationResult,
    get_completed_course_codes,
    validate_term_plan,
)


def _serialize_validation(result: ValidationResult) -> dict[str, Any]:
    return {
        "valid": result.valid,
        "total_ects": result.total_ects,
        "max_ects": result.max_ects,
        "rule_codes": result.rule_codes,
        "warnings": result.warnings,
        "violations": [
            {"code": v.code, "message": v.message, "courses": list(v.courses)}
            for v in result.violations
        ],
    }


class AcademicService:
    """Öğrenci, ders, dönem, geçmiş ve doğrulanmış dönem planı iş akışları."""

    def __init__(self, db: Session):
        self.repo = AcademicRepository(db)

    # -----------------------------------------------------------------------
    # Öğrenciler
    # -----------------------------------------------------------------------

    def list_students(self) -> list[dict[str, Any]]:
        return self.repo.list_students()

    def get_student(self, student_id: int) -> dict[str, Any]:
        return self.repo.get_student(student_id)

    def create_student(self, takma_ad: str, seviye: int, hedef: str | None) -> dict[str, Any]:
        return self.repo.create_student(takma_ad=takma_ad, seviye=seviye, hedef=hedef)

    def update_student(self, student_id: int, updates: dict[str, Any]) -> dict[str, Any]:
        return self.repo.update_student(student_id=student_id, updates=updates)

    def delete_student(self, student_id: int) -> None:
        self.repo.delete_student(student_id)

    # -----------------------------------------------------------------------
    # Dersler
    # -----------------------------------------------------------------------

    def list_courses(self) -> list[dict[str, Any]]:
        return self.repo.list_courses()

    def get_course(self, course_id: int) -> dict[str, Any]:
        return self.repo.get_course(course_id)

    def create_course(
        self,
        kod: str,
        ad: str,
        akts: int,
        zaman_dilimi: str | None,
        onkosullar: list[str],
    ) -> dict[str, Any]:
        return self.repo.create_course(
            kod=kod,
            ad=ad,
            akts=akts,
            zaman_dilimi=zaman_dilimi,
            onkosullar=onkosullar,
        )

    def update_course(self, course_id: int, updates: dict[str, Any]) -> dict[str, Any]:
        return self.repo.update_course(course_id=course_id, updates=updates)

    def delete_course(self, course_id: int) -> None:
        self.repo.delete_course(course_id)

    # -----------------------------------------------------------------------
    # Dönemler
    # -----------------------------------------------------------------------

    def list_terms(self) -> list[dict[str, Any]]:
        return self.repo.list_terms()

    def get_term(self, term_id: int) -> dict[str, Any]:
        return self.repo.get_term(term_id)

    def create_term(self, yil: int, ad: str, max_akts: int) -> dict[str, Any]:
        return self.repo.create_term(yil=yil, ad=ad, max_akts=max_akts)

    def update_term(self, term_id: int, updates: dict[str, Any]) -> dict[str, Any]:
        return self.repo.update_term(term_id=term_id, updates=updates)

    def delete_term(self, term_id: int) -> None:
        self.repo.delete_term(term_id)

    # -----------------------------------------------------------------------
    # Akademik Geçmiş (DersKaydi)
    # -----------------------------------------------------------------------

    def get_academic_history(self, student_id: int) -> dict[str, Any]:
        student = self.repo.get_student(student_id)
        records = self.repo.list_enrollments(student_id)
        completed_codes = sorted(get_completed_course_codes(records))
        catalog = self.repo.get_course_catalog()
        completed_ects = sum(int(catalog[c]["akts"]) for c in completed_codes if c in catalog)
        return {
            "ogrenci_id": student["id"],
            "takma_ad": student["takma_ad"],
            "kayitlar": records,
            "tamamlanan_ders_kodlari": completed_codes,
            "tamamlanan_akts": completed_ects,
        }

    def create_enrollment(
        self,
        student_id: int,
        course_id: int | None,
        course_code: str | None,
        term_id: int | None,
        durum: str,
        sonuc: str | None,
    ) -> dict[str, Any]:
        return self.repo.create_enrollment(
            student_id=student_id,
            course_id=course_id,
            course_code=course_code,
            term_id=term_id,
            durum=durum,
            sonuc=sonuc,
        )

    def update_enrollment(
        self,
        student_id: int,
        record_id: int,
        updates: dict[str, Any],
    ) -> dict[str, Any]:
        return self.repo.update_enrollment(student_id=student_id, record_id=record_id, updates=updates)

    def delete_enrollment(self, student_id: int, record_id: int) -> None:
        self.repo.delete_enrollment(student_id=student_id, record_id=record_id)

    # -----------------------------------------------------------------------
    # Deterministik Plan Doğrulama ve Dönem Planı CRUD
    # -----------------------------------------------------------------------

    def validate_plan(
        self,
        student_id: int,
        course_codes: list[str],
        term_id: int | None = None,
        max_ects: int | None = None,
    ) -> dict[str, Any]:
        self.repo.get_student(student_id)
        if max_ects is not None:
            effective_max_ects = max_ects
        elif term_id is not None:
            term = self.repo.get_term(term_id)
            effective_max_ects = int(term["max_akts"])
        else:
            effective_max_ects = int(settings.max_ects_per_term)

        records = self.repo.list_enrollments(student_id)
        completed = get_completed_course_codes(records)
        catalog = self.repo.get_course_catalog()
        result = validate_term_plan(
            selected_course_codes=course_codes,
            completed_course_codes=completed,
            course_catalog=catalog,
            max_ects=effective_max_ects,
        )
        return _serialize_validation(result)

    def _enrich_plan(self, plan: dict[str, Any]) -> dict[str, Any]:
        validation = self.validate_plan(
            student_id=plan["ogrenci_id"],
            course_codes=plan["ders_kodlari"],
            term_id=plan["donem_id"],
        )
        return {**plan, "validation": validation}

    def list_plans(
        self,
        student_id: int | None = None,
        term_id: int | None = None,
    ) -> list[dict[str, Any]]:
        plans = self.repo.list_plans(student_id=student_id, term_id=term_id)
        return [self._enrich_plan(p) for p in plans]

    def get_plan(self, plan_id: int) -> dict[str, Any]:
        plan = self.repo.get_plan(plan_id)
        return self._enrich_plan(plan)

    def _enforce_plan_rules_and_resolve_ids(
        self,
        student_id: int,
        term_id: int,
        durum: str,
        course_codes: list[str],
    ) -> tuple[list[int], dict[str, Any]]:
        validation = self.validate_plan(
            student_id=student_id,
            course_codes=course_codes,
            term_id=term_id,
        )
        rule_codes = set(validation["rule_codes"])
        # K-01 (bilinmeyen ders) ve K-05 (mükerrer ders) taslakta bile engellenir.
        if "K-01" in rule_codes or "K-05" in rule_codes:
            raise ValidationDomainError(
                "Plan katalog dışı veya mükerrer ders içeriyor.",
                validation=validation,
            )
        if durum == "kaydedildi" and not validation["valid"]:
            raise ValidationDomainError(
                "Akademik kural ihlali içeren plan kaydedildi durumuna alınamaz.",
                validation=validation,
            )
        catalog = self.repo.get_course_catalog()
        course_ids = [int(catalog[code]["id"]) for code in course_codes]
        return course_ids, validation

    def create_plan(
        self,
        student_id: int,
        term_id: int,
        durum: str,
        course_codes: list[str],
    ) -> dict[str, Any]:
        self.repo.get_student(student_id)
        self.repo.get_term(term_id)
        course_ids, validation = self._enforce_plan_rules_and_resolve_ids(
            student_id=student_id,
            term_id=term_id,
            durum=durum,
            course_codes=course_codes,
        )
        plan = self.repo.create_plan(
            student_id=student_id,
            term_id=term_id,
            durum=durum,
            course_ids=course_ids,
        )
        return {**plan, "validation": validation}

    def update_plan(
        self,
        plan_id: int,
        durum: str | None = None,
        course_codes: list[str] | None = None,
    ) -> dict[str, Any]:
        existing = self.repo.get_plan(plan_id)
        target_durum = durum if durum is not None else existing["durum"]
        target_codes = course_codes if course_codes is not None else existing["ders_kodlari"]
        course_ids, validation = self._enforce_plan_rules_and_resolve_ids(
            student_id=existing["ogrenci_id"],
            term_id=existing["donem_id"],
            durum=target_durum,
            course_codes=target_codes,
        )
        plan = self.repo.update_plan(
            plan_id=plan_id,
            durum=target_durum,
            course_ids=course_ids if course_codes is not None else None,
        )
        return {**plan, "validation": validation}

    def delete_plan(self, plan_id: int) -> None:
        self.repo.delete_plan(plan_id)

    # -----------------------------------------------------------------------
    # AI Öneri Servisi (P3-13 / FR-06, FR-07, FR-09)
    # -----------------------------------------------------------------------

    def generate_ai_recommendation(
        self,
        student_id: int,
        term_id: int | None = None,
        goal_override: str | None = None,
        max_ects: int | None = None,
    ) -> dict[str, Any]:
        student = self.repo.get_student(student_id)
        if term_id is not None:
            term = self.repo.get_term(term_id)
            term_year = int(term["yil"])
            term_name = str(term["ad"])
            effective_max_ects = int(max_ects if max_ects is not None else term["max_akts"])
        else:
            term_year = 2026
            term_name = "guz"
            effective_max_ects = int(
                max_ects if max_ects is not None else settings.max_ects_per_term
            )

        records = self.repo.list_enrollments(student_id)
        completed = get_completed_course_codes(records)
        catalog = self.repo.get_course_catalog()
        effective_goal = goal_override or student.get("hedef") or "Genel Akademik Gelişim"

        return recommend_courses(
            student_goal=effective_goal,
            student_level=int(student["seviye"]),
            term_year=term_year,
            term_name=term_name,
            max_ects=effective_max_ects,
            completed_courses=completed,
            course_catalog=catalog,
        )
