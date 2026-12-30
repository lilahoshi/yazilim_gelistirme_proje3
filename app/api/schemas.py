"""
P3-08 — CRUD ve Dönem Planlama Pydantic Şemaları (Leyla Kurt)

- Tüm istek modelleri `extra="forbid"` ile gerçek kişisel veri (PII) alanlarının
  (ad_soyad, tc_no, eposta, telefon vb.) gönderimini 422 ile reddeder (NFR-03).
- `seviye`, `donem.yil`, `donem.ad` ve `durum` alanları hem P3-03 JSON hem
  P3-04/P3-07 ER formatlarını normalize ederek kabul eder.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.config import settings


def _normalize_seviye(value: object) -> int:
    if isinstance(value, bool):
        raise ValueError("seviye boolean olamaz.")
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        stripped = value.strip()
        match = re.match(r"^(\d+)", stripped)
        if match:
            return int(match.group(1))
    raise ValueError("seviye 1 ile 6 arasında bir sınıf düzeyi olmalıdır.")


def _normalize_term_year(value: object) -> int:
    if isinstance(value, bool):
        raise ValueError("yil boolean olamaz.")
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        stripped = value.strip()
        match = re.match(r"^(\d{4})(?:\s*-\s*\d{4})?$", stripped)
        if match:
            return int(match.group(1))
    raise ValueError("yil 2000-2100 aralığında bir yıl veya '2026-2027' formatında olmalıdır.")


def _normalize_term_name(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("ad metin olmalıdır (guz, bahar, yaz).")
    lowered = (
        value.strip()
        .replace("İ", "i")
        .replace("I", "ı")
        .lower()
        .translate(str.maketrans("ğüşöçı", "gusoci"))
    )
    if lowered in {"guz", "bahar", "yaz"}:
        return lowered
    raise ValueError("ad yalnızca 'guz', 'bahar' veya 'yaz' olabilir.")


def _normalize_enrollment_status(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("durum metin olmalıdır.")
    lowered = (
        value.strip()
        .replace("İ", "i")
        .replace("I", "ı")
        .lower()
        .translate(str.maketrans("ğüşöçı", "gusoci"))
    )
    mapping = {
        "tamamlandi": "tamamlandi",
        "devam": "devam_ediyor",
        "devam_ediyor": "devam_ediyor",
        "kaldi": "basarisiz",
        "basarisiz": "basarisiz",
    }
    if lowered in mapping:
        return mapping[lowered]
    raise ValueError("durum yalnızca 'tamamlandi', 'devam_ediyor' veya 'basarisiz' olabilir.")


def _normalize_code(value: str) -> str:
    code = value.strip().upper()
    if not code:
        raise ValueError("Ders kodu boş olamaz.")
    if len(code) > 20:
        raise ValueError("Ders kodu en fazla 20 karakter olabilir.")
    return code


def _normalize_time_slot(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = (
        value.strip()
        .replace("ç", "c")
        .replace("Ç", "C")
        .replace("ğ", "g")
        .replace("Ğ", "G")
        .replace("ş", "s")
        .replace("Ş", "S")
        .replace("ü", "u")
        .replace("Ü", "U")
        .replace("ö", "o")
        .replace("Ö", "O")
        .replace("ı", "i")
        .replace("İ", "I")
        .upper()
    )
    normalized = re.sub(r"\s*-\s*", "-", normalized)
    if not re.match(r"^(PZT|SAL|CAR|PER|CUM|CMT|PAZ)-\d{2}:\d{2}$", normalized):
        raise ValueError("zaman_dilimi 'GUN-SS:DD' biçiminde olmalıdır (ör. PZT-13:00).")
    return normalized


def _reject_null_required_fields(model: BaseModel, required_fields: tuple[str, ...]) -> None:
    for field_name in required_fields:
        if field_name in model.model_fields_set and getattr(model, field_name) is None:
            raise ValueError(f"Zorunlu alan null olamaz: {field_name}")


def _merge_prereq_codes(onkosul: str | None, onkosullar: list[str] | None) -> list[str]:
    merged: list[str] = []
    seen: set[str] = set()
    if onkosul is not None and onkosul.strip():
        code = _normalize_code(onkosul)
        if code not in seen:
            seen.add(code)
            merged.append(code)
    if onkosullar:
        for item in onkosullar:
            code = _normalize_code(item)
            if code not in seen:
                seen.add(code)
                merged.append(code)
    return merged


class StrictRequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# ---------------------------------------------------------------------------
# Öğrenci & Hedef (FR-01)
# ---------------------------------------------------------------------------


class GoalRead(BaseModel):
    id: int
    aciklama: str
    aktif: bool


class StudentCreate(StrictRequestModel):
    takma_ad: str = Field(..., min_length=2, max_length=50)
    seviye: int = Field(..., ge=1, le=6)
    hedef: str | None = Field(default=None, min_length=2, max_length=255)

    @field_validator("takma_ad")
    @classmethod
    def reject_email_like_alias(cls, value: str) -> str:
        if "@" in value:
            raise ValueError("takma_ad e-posta adresi içeremez (NFR-03).")
        return value

    @field_validator("seviye", mode="before")
    @classmethod
    def parse_seviye(cls, value: object) -> int:
        return _normalize_seviye(value)


class StudentUpdate(StrictRequestModel):
    takma_ad: str | None = Field(default=None, min_length=2, max_length=50)
    seviye: int | None = Field(default=None, ge=1, le=6)
    hedef: str | None = Field(default=None, min_length=2, max_length=255)

    @field_validator("takma_ad")
    @classmethod
    def reject_email_like_alias(cls, value: str | None) -> str | None:
        if value is not None and "@" in value:
            raise ValueError("takma_ad e-posta adresi içeremez (NFR-03).")
        return value

    @field_validator("seviye", mode="before")
    @classmethod
    def parse_seviye(cls, value: object) -> int | None:
        if value is None:
            return None
        return _normalize_seviye(value)

    @model_validator(mode="after")
    def reject_nulls(self) -> StudentUpdate:
        _reject_null_required_fields(self, ("takma_ad", "seviye"))
        return self


class StudentRead(BaseModel):
    id: int
    takma_ad: str
    seviye: int
    hedef: str | None = None
    hedefler: list[GoalRead] = Field(default_factory=list)
    olusturma_tarihi: datetime


# ---------------------------------------------------------------------------
# Ders Kataloğu (FR-02)
# ---------------------------------------------------------------------------


class CourseCreate(StrictRequestModel):
    kod: str = Field(..., min_length=2, max_length=20)
    ad: str = Field(..., min_length=2, max_length=100)
    akts: int = Field(..., ge=1, le=30)
    zaman_dilimi: str | None = Field(default=None, min_length=2, max_length=30)
    onkosul: str | None = Field(default=None, max_length=20)
    onkosullar: list[str] = Field(default_factory=list)

    @field_validator("kod")
    @classmethod
    def normalize_kod(cls, value: str) -> str:
        return _normalize_code(value)

    @field_validator("zaman_dilimi")
    @classmethod
    def normalize_zaman_dilimi(cls, value: str | None) -> str | None:
        return _normalize_time_slot(value)

    @model_validator(mode="after")
    def merge_and_check_prereqs(self) -> CourseCreate:
        merged = _merge_prereq_codes(self.onkosul, self.onkosullar)
        if self.kod in merged:
            raise ValueError("Bir ders kendisini ön koşul olarak alamaz.")
        self.onkosullar = merged
        self.onkosul = merged[0] if merged else None
        return self


class CourseUpdate(StrictRequestModel):
    kod: str | None = Field(default=None, min_length=2, max_length=20)
    ad: str | None = Field(default=None, min_length=2, max_length=100)
    akts: int | None = Field(default=None, ge=1, le=30)
    zaman_dilimi: str | None = Field(default=None, min_length=2, max_length=30)
    onkosul: str | None = Field(default=None, max_length=20)
    onkosullar: list[str] | None = None

    @field_validator("kod")
    @classmethod
    def normalize_kod(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _normalize_code(value)

    @field_validator("zaman_dilimi")
    @classmethod
    def normalize_zaman_dilimi(cls, value: str | None) -> str | None:
        return _normalize_time_slot(value)

    @model_validator(mode="after")
    def normalize_prereqs(self) -> CourseUpdate:
        _reject_null_required_fields(self, ("kod", "ad", "akts"))
        if "onkosul" in self.model_fields_set or "onkosullar" in self.model_fields_set:
            merged = _merge_prereq_codes(self.onkosul, self.onkosullar)
            if self.kod and self.kod in merged:
                raise ValueError("Bir ders kendisini ön koşul olarak alamaz.")
            self.onkosullar = merged
            self.onkosul = merged[0] if merged else None
        return self


class CourseRead(BaseModel):
    id: int
    kod: str
    ad: str
    akts: int
    zaman_dilimi: str | None = None
    onkosul: str | None = None
    onkosullar: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Dönem (FR-02)
# ---------------------------------------------------------------------------


class TermCreate(StrictRequestModel):
    yil: int = Field(..., ge=2000, le=2100)
    ad: Literal["guz", "bahar", "yaz"]
    max_akts: int = Field(default_factory=lambda: settings.max_ects_per_term, ge=1, le=60)

    @field_validator("yil", mode="before")
    @classmethod
    def parse_yil(cls, value: object) -> int:
        return _normalize_term_year(value)

    @field_validator("ad", mode="before")
    @classmethod
    def parse_ad(cls, value: object) -> str:
        return _normalize_term_name(value)


class TermUpdate(StrictRequestModel):
    yil: int | None = Field(default=None, ge=2000, le=2100)
    ad: Literal["guz", "bahar", "yaz"] | None = None
    max_akts: int | None = Field(default=None, ge=1, le=60)

    @field_validator("yil", mode="before")
    @classmethod
    def parse_yil(cls, value: object) -> int | None:
        if value is None:
            return None
        return _normalize_term_year(value)

    @field_validator("ad", mode="before")
    @classmethod
    def parse_ad(cls, value: object) -> str | None:
        if value is None:
            return None
        return _normalize_term_name(value)

    @model_validator(mode="after")
    def reject_nulls(self) -> TermUpdate:
        _reject_null_required_fields(self, ("yil", "ad", "max_akts"))
        return self


class TermRead(BaseModel):
    id: int
    yil: int
    ad: Literal["guz", "bahar", "yaz"]
    max_akts: int


# ---------------------------------------------------------------------------
# Akademik Geçmiş / Ders Kayıtları (FR-03)
# ---------------------------------------------------------------------------


class EnrollmentCreate(StrictRequestModel):
    ders_id: int | None = Field(default=None, ge=1)
    ders_kodu: str | None = Field(default=None, min_length=2, max_length=20)
    donem_id: int | None = Field(default=None, ge=1)
    durum: Literal["tamamlandi", "devam_ediyor", "basarisiz"]
    sonuc: str | None = Field(default=None, max_length=20)

    @field_validator("ders_kodu")
    @classmethod
    def normalize_ders_kodu(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _normalize_code(value)

    @field_validator("durum", mode="before")
    @classmethod
    def parse_durum(cls, value: object) -> str:
        return _normalize_enrollment_status(value)

    @model_validator(mode="after")
    def require_course_identifier(self) -> EnrollmentCreate:
        if self.ders_id is None and self.ders_kodu is None:
            raise ValueError("ders_id veya ders_kodu alanlarından en az biri zorunludur.")
        return self


class EnrollmentUpdate(StrictRequestModel):
    donem_id: int | None = Field(default=None, ge=1)
    durum: Literal["tamamlandi", "devam_ediyor", "basarisiz"] | None = None
    sonuc: str | None = Field(default=None, max_length=20)

    @field_validator("durum", mode="before")
    @classmethod
    def parse_durum(cls, value: object) -> str | None:
        if value is None:
            return None
        return _normalize_enrollment_status(value)

    @model_validator(mode="after")
    def reject_nulls(self) -> EnrollmentUpdate:
        _reject_null_required_fields(self, ("durum",))
        return self


class EnrollmentRead(BaseModel):
    id: int
    ogrenci_id: int
    ders_id: int
    ders_kodu: str
    ders_adi: str
    akts: int
    donem_id: int | None = None
    durum: str
    sonuc: str | None = None


class AcademicHistoryResponse(BaseModel):
    ogrenci_id: int
    takma_ad: str
    kayitlar: list[EnrollmentRead] = Field(default_factory=list)
    tamamlanan_ders_kodlari: list[str] = Field(default_factory=list)
    tamamlanan_akts: int = 0


# ---------------------------------------------------------------------------
# Dönem Planı ve Deterministik Doğrulama (FR-04, FR-05)
# ---------------------------------------------------------------------------


class RuleViolationRead(BaseModel):
    code: str
    message: str
    courses: list[str] = Field(default_factory=list)


class PlanValidationResponse(BaseModel):
    valid: bool
    total_ects: int
    max_ects: int
    rule_codes: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    violations: list[RuleViolationRead] = Field(default_factory=list)


class PlanValidateRequest(StrictRequestModel):
    ogrenci_id: int = Field(..., ge=1)
    donem_id: int | None = Field(default=None, ge=1)
    ders_kodlari: list[str] = Field(default_factory=list)
    max_akts: int | None = Field(default=None, ge=1, le=60)

    @field_validator("ders_kodlari")
    @classmethod
    def normalize_codes_preserve_duplicates(cls, values: list[str]) -> list[str]:
        # K-05 mükerrer ders kontrolü için bilinçli olarak tekilleştirme yapılmaz.
        return [_normalize_code(code) for code in values]


class PlanCreate(StrictRequestModel):
    ogrenci_id: int = Field(..., ge=1)
    donem_id: int = Field(..., ge=1)
    durum: Literal["taslak", "kaydedildi"] = "taslak"
    ders_kodlari: list[str] = Field(default_factory=list)

    @field_validator("ders_kodlari")
    @classmethod
    def normalize_codes_preserve_duplicates(cls, values: list[str]) -> list[str]:
        return [_normalize_code(code) for code in values]


class PlanUpdate(StrictRequestModel):
    durum: Literal["taslak", "kaydedildi"] | None = None
    ders_kodlari: list[str] | None = None

    @field_validator("ders_kodlari")
    @classmethod
    def normalize_codes_preserve_duplicates(cls, values: list[str] | None) -> list[str] | None:
        if values is None:
            return None
        return [_normalize_code(code) for code in values]

    @model_validator(mode="after")
    def reject_nulls(self) -> PlanUpdate:
        _reject_null_required_fields(self, ("durum", "ders_kodlari"))
        return self


class PlanRead(BaseModel):
    id: int
    ogrenci_id: int
    donem_id: int
    durum: Literal["taslak", "kaydedildi"]
    olusturma_tarihi: datetime
    ders_kodlari: list[str] = Field(default_factory=list)
    dersler: list[CourseRead] = Field(default_factory=list)
    toplam_akts: int = 0
    validation: PlanValidationResponse


# ---------------------------------------------------------------------------
# AI Öneri Servisi (FR-06, FR-07, FR-09, NFR-05, NFR-06)
# ---------------------------------------------------------------------------


class AIRecommendationRequest(StrictRequestModel):
    ogrenci_id: int = Field(..., ge=1)
    donem_id: int | None = Field(default=None, ge=1)
    plan_id: int | None = Field(default=None, ge=1)
    hedef: str | None = Field(default=None, min_length=2, max_length=255)
    max_akts: int | None = Field(default=None, ge=1, le=60)


class AISuggestedCourseRead(BaseModel):
    kod: str
    ad: str
    akts: int
    gerekce: str
    onkosul_uygun: bool


class AIRecommendationResponse(BaseModel):
    available: bool
    provider: str
    model_surumu: str
    ozet: str
    gerekce: str
    onerilen_dersler: list[AISuggestedCourseRead] = Field(default_factory=list)
    toplam_akts: int = 0
    akts_uygun: bool = True
    kural_gecerli: bool = False
    uyarilar: list[str] = Field(default_factory=list)
    elenen_kodlar: list[str] = Field(default_factory=list)
    notice: str
    oneri_id: int | None = None
    plan_id: int | None = None
    durum: Literal["beklemede", "kabul", "reddedildi", "duzenlendi"] | None = None
    olusturma_tarihi: datetime | None = None


class AIRecommendationCourseRead(BaseModel):
    ders_id: int
    kod: str
    ad: str
    akts: int
    onkosul_uygun: bool


class AIRecommendationHistoryRead(BaseModel):
    id: int
    ogrenci_id: int
    plan_id: int
    donem_id: int
    hedef_id: int | None = None
    ozet: str
    gerekce: str
    uyari: str | None = None
    durum: Literal["beklemede", "kabul", "reddedildi", "duzenlendi"]
    akts_uygun: bool
    model_surumu: str
    olusturma_tarihi: datetime
    karar_tarihi: datetime | None = None
    dersler: list[AIRecommendationCourseRead] = Field(default_factory=list)
    toplam_akts: int = 0
    notice: str


class AIRecommendationDecisionUpdate(StrictRequestModel):
    durum: Literal["kabul", "reddedildi", "duzenlendi"]

    @field_validator("durum", mode="before")
    @classmethod
    def normalize_decision(cls, value: object) -> object:
        if isinstance(value, str):
            norm = value.strip().lower()
            if norm == "red":
                return "reddedildi"
            return norm
        return value
