"""
P3-08 — CRUD ve Dönem Planlama API Uçları (Leyla Kurt)

Öğrenci profili (FR-01), ders kataloğu ve dönem yönetimi (FR-02),
akademik geçmiş (FR-03), dönem planı CRUD/kalıcılık (FR-04, AC-01) ve
deterministik kural doğrulama (FR-05, NFR-04) uçları.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response, status
from sqlalchemy.orm import Session

from app.api.repository import ConflictError, NotFoundError, ValidationDomainError
from app.api.schemas import (
    AcademicHistoryResponse,
    AIRecommendationDecisionUpdate,
    AIRecommendationHistoryRead,
    AIRecommendationRequest,
    AIRecommendationResponse,
    CourseCreate,
    CourseRead,
    CourseUpdate,
    EnrollmentCreate,
    EnrollmentRead,
    EnrollmentUpdate,
    PlanCreate,
    PlanRead,
    PlanUpdate,
    PlanValidateRequest,
    PlanValidationResponse,
    StudentCreate,
    StudentRead,
    StudentUpdate,
    TermCreate,
    TermRead,
    TermUpdate,
)
from app.api.service import AcademicService
from app.db.database import get_db

router = APIRouter(prefix="/api", tags=["api"])

MAX_DB_ID = 2_147_483_647
DbId = Annotated[int, Path(ge=1, le=MAX_DB_ID)]


def _handle_domain_error(exc: Exception) -> HTTPException:
    if isinstance(exc, NotFoundError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, ConflictError):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    if isinstance(exc, ValidationDomainError):
        if exc.validation is not None:
            return HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={"message": exc.message, "validation": exc.validation},
            )
        return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=exc.message)
    raise exc


@router.get("/status")
def api_status():
    return {
        "module": "proje3-api",
        "status": "ready",
        "message": "CRUD, akademik geçmiş, dönem planlama ve kural doğrulama uçları hazır (P3-08).",
    }


# ---------------------------------------------------------------------------
# Öğrenciler (FR-01)
# ---------------------------------------------------------------------------


@router.get("/students", response_model=list[StudentRead])
def list_students(db: Session = Depends(get_db)):
    return AcademicService(db).list_students()


@router.post("/students", response_model=StudentRead, status_code=status.HTTP_201_CREATED)
def create_student(payload: StudentCreate, db: Session = Depends(get_db)):
    try:
        return AcademicService(db).create_student(
            takma_ad=payload.takma_ad,
            seviye=payload.seviye,
            hedef=payload.hedef,
        )
    except (NotFoundError, ConflictError, ValidationDomainError) as exc:
        raise _handle_domain_error(exc) from exc


@router.get("/students/{student_id}", response_model=StudentRead)
def get_student(student_id: DbId, db: Session = Depends(get_db)):
    try:
        return AcademicService(db).get_student(student_id)
    except (NotFoundError, ConflictError, ValidationDomainError) as exc:
        raise _handle_domain_error(exc) from exc


@router.put("/students/{student_id}", response_model=StudentRead)
def update_student(student_id: DbId, payload: StudentUpdate, db: Session = Depends(get_db)):
    try:
        updates = payload.model_dump(exclude_unset=True)
        return AcademicService(db).update_student(student_id, updates)
    except (NotFoundError, ConflictError, ValidationDomainError) as exc:
        raise _handle_domain_error(exc) from exc


@router.delete("/students/{student_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_student(student_id: DbId, db: Session = Depends(get_db)):
    try:
        AcademicService(db).delete_student(student_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except (NotFoundError, ConflictError, ValidationDomainError) as exc:
        raise _handle_domain_error(exc) from exc


# ---------------------------------------------------------------------------
# Ders Kataloğu (FR-02)
# ---------------------------------------------------------------------------


@router.get("/courses", response_model=list[CourseRead])
def list_courses(db: Session = Depends(get_db)):
    return AcademicService(db).list_courses()


@router.post("/courses", response_model=CourseRead, status_code=status.HTTP_201_CREATED)
def create_course(payload: CourseCreate, db: Session = Depends(get_db)):
    try:
        return AcademicService(db).create_course(
            kod=payload.kod,
            ad=payload.ad,
            akts=payload.akts,
            zaman_dilimi=payload.zaman_dilimi,
            onkosullar=payload.onkosullar,
        )
    except (NotFoundError, ConflictError, ValidationDomainError) as exc:
        raise _handle_domain_error(exc) from exc


@router.get("/courses/{course_id}", response_model=CourseRead)
def get_course(course_id: DbId, db: Session = Depends(get_db)):
    try:
        return AcademicService(db).get_course(course_id)
    except (NotFoundError, ConflictError, ValidationDomainError) as exc:
        raise _handle_domain_error(exc) from exc


@router.put("/courses/{course_id}", response_model=CourseRead)
def update_course(course_id: DbId, payload: CourseUpdate, db: Session = Depends(get_db)):
    try:
        updates = payload.model_dump(exclude_unset=True)
        updates.pop("onkosul", None)
        return AcademicService(db).update_course(course_id, updates)
    except (NotFoundError, ConflictError, ValidationDomainError) as exc:
        raise _handle_domain_error(exc) from exc


@router.delete("/courses/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_course(course_id: DbId, db: Session = Depends(get_db)):
    try:
        AcademicService(db).delete_course(course_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except (NotFoundError, ConflictError, ValidationDomainError) as exc:
        raise _handle_domain_error(exc) from exc


# ---------------------------------------------------------------------------
# Dönemler (FR-02)
# ---------------------------------------------------------------------------


@router.get("/terms", response_model=list[TermRead])
def list_terms(db: Session = Depends(get_db)):
    return AcademicService(db).list_terms()


@router.post("/terms", response_model=TermRead, status_code=status.HTTP_201_CREATED)
def create_term(payload: TermCreate, db: Session = Depends(get_db)):
    try:
        return AcademicService(db).create_term(
            yil=payload.yil,
            ad=payload.ad,
            max_akts=payload.max_akts,
        )
    except (NotFoundError, ConflictError, ValidationDomainError) as exc:
        raise _handle_domain_error(exc) from exc


@router.get("/terms/{term_id}", response_model=TermRead)
def get_term(term_id: DbId, db: Session = Depends(get_db)):
    try:
        return AcademicService(db).get_term(term_id)
    except (NotFoundError, ConflictError, ValidationDomainError) as exc:
        raise _handle_domain_error(exc) from exc


@router.put("/terms/{term_id}", response_model=TermRead)
def update_term(term_id: DbId, payload: TermUpdate, db: Session = Depends(get_db)):
    try:
        updates = payload.model_dump(exclude_unset=True)
        return AcademicService(db).update_term(term_id, updates)
    except (NotFoundError, ConflictError, ValidationDomainError) as exc:
        raise _handle_domain_error(exc) from exc


@router.delete("/terms/{term_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_term(term_id: DbId, db: Session = Depends(get_db)):
    try:
        AcademicService(db).delete_term(term_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except (NotFoundError, ConflictError, ValidationDomainError) as exc:
        raise _handle_domain_error(exc) from exc


# ---------------------------------------------------------------------------
# Akademik Geçmiş / Ders Kayıtları (FR-03)
# ---------------------------------------------------------------------------


@router.get("/students/{student_id}/records", response_model=AcademicHistoryResponse)
def get_student_records(student_id: DbId, db: Session = Depends(get_db)):
    try:
        return AcademicService(db).get_academic_history(student_id)
    except (NotFoundError, ConflictError, ValidationDomainError) as exc:
        raise _handle_domain_error(exc) from exc


@router.post(
    "/students/{student_id}/records",
    response_model=EnrollmentRead,
    status_code=status.HTTP_201_CREATED,
)
def create_student_record(
    student_id: DbId,
    payload: EnrollmentCreate,
    db: Session = Depends(get_db),
):
    try:
        return AcademicService(db).create_enrollment(
            student_id=student_id,
            course_id=payload.ders_id,
            course_code=payload.ders_kodu,
            term_id=payload.donem_id,
            durum=payload.durum,
            sonuc=payload.sonuc,
        )
    except (NotFoundError, ConflictError, ValidationDomainError) as exc:
        raise _handle_domain_error(exc) from exc


@router.put("/students/{student_id}/records/{record_id}", response_model=EnrollmentRead)
def update_student_record(
    student_id: DbId,
    record_id: DbId,
    payload: EnrollmentUpdate,
    db: Session = Depends(get_db),
):
    try:
        updates = payload.model_dump(exclude_unset=True)
        return AcademicService(db).update_enrollment(student_id, record_id, updates)
    except (NotFoundError, ConflictError, ValidationDomainError) as exc:
        raise _handle_domain_error(exc) from exc


@router.delete(
    "/students/{student_id}/records/{record_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_student_record(student_id: DbId, record_id: DbId, db: Session = Depends(get_db)):
    try:
        AcademicService(db).delete_enrollment(student_id, record_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except (NotFoundError, ConflictError, ValidationDomainError) as exc:
        raise _handle_domain_error(exc) from exc


# ---------------------------------------------------------------------------
# Dönem Planları ve Deterministik Doğrulama (FR-04, FR-05, AC-01)
# ---------------------------------------------------------------------------


@router.post("/plans/validate", response_model=PlanValidationResponse)
def validate_plan(payload: PlanValidateRequest, db: Session = Depends(get_db)):
    try:
        return AcademicService(db).validate_plan(
            student_id=payload.ogrenci_id,
            course_codes=payload.ders_kodlari,
            term_id=payload.donem_id,
            max_ects=payload.max_akts,
        )
    except (NotFoundError, ConflictError, ValidationDomainError) as exc:
        raise _handle_domain_error(exc) from exc


@router.get("/plans", response_model=list[PlanRead])
def list_plans(
    ogrenci_id: int | None = Query(default=None, ge=1, le=MAX_DB_ID),
    donem_id: int | None = Query(default=None, ge=1, le=MAX_DB_ID),
    db: Session = Depends(get_db),
):
    return AcademicService(db).list_plans(student_id=ogrenci_id, term_id=donem_id)


@router.post("/plans", response_model=PlanRead, status_code=status.HTTP_201_CREATED)
def create_plan(payload: PlanCreate, db: Session = Depends(get_db)):
    try:
        return AcademicService(db).create_plan(
            student_id=payload.ogrenci_id,
            term_id=payload.donem_id,
            durum=payload.durum,
            course_codes=payload.ders_kodlari,
        )
    except (NotFoundError, ConflictError, ValidationDomainError) as exc:
        raise _handle_domain_error(exc) from exc


@router.get("/plans/{plan_id}", response_model=PlanRead)
def get_plan(plan_id: DbId, db: Session = Depends(get_db)):
    try:
        return AcademicService(db).get_plan(plan_id)
    except (NotFoundError, ConflictError, ValidationDomainError) as exc:
        raise _handle_domain_error(exc) from exc


@router.put("/plans/{plan_id}", response_model=PlanRead)
def update_plan(plan_id: DbId, payload: PlanUpdate, db: Session = Depends(get_db)):
    try:
        return AcademicService(db).update_plan(
            plan_id=plan_id,
            durum=payload.durum,
            course_codes=payload.ders_kodlari,
        )
    except (NotFoundError, ConflictError, ValidationDomainError) as exc:
        raise _handle_domain_error(exc) from exc


@router.delete("/plans/{plan_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_plan(plan_id: DbId, db: Session = Depends(get_db)):
    try:
        AcademicService(db).delete_plan(plan_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except (NotFoundError, ConflictError, ValidationDomainError) as exc:
        raise _handle_domain_error(exc) from exc


# ---------------------------------------------------------------------------
# AI Öneri Servisi ve Öneri Geçmişi (P3-13, P3-15 / FR-06..FR-09, AC-07)
# ---------------------------------------------------------------------------


@router.post("/ai/recommend", response_model=AIRecommendationResponse)
def ai_recommend(payload: AIRecommendationRequest, db: Session = Depends(get_db)):
    try:
        return AcademicService(db).generate_ai_recommendation(
            student_id=payload.ogrenci_id,
            term_id=payload.donem_id,
            plan_id=payload.plan_id,
            goal_override=payload.hedef,
            max_ects=payload.max_akts,
        )
    except (NotFoundError, ConflictError, ValidationDomainError) as exc:
        raise _handle_domain_error(exc) from exc


@router.get("/ai/recommendations", response_model=list[AIRecommendationHistoryRead])
def list_ai_recommendations(
    ogrenci_id: int | None = Query(default=None, ge=1, le=MAX_DB_ID),
    plan_id: int | None = Query(default=None, ge=1, le=MAX_DB_ID),
    donem_id: int | None = Query(default=None, ge=1, le=MAX_DB_ID),
    durum: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    try:
        return AcademicService(db).list_ai_recommendations(
            student_id=ogrenci_id,
            plan_id=plan_id,
            term_id=donem_id,
            durum=durum,
        )
    except (NotFoundError, ConflictError, ValidationDomainError) as exc:
        raise _handle_domain_error(exc) from exc


@router.get("/ai/recommendations/{oneri_id}", response_model=AIRecommendationHistoryRead)
def get_ai_recommendation(oneri_id: DbId, db: Session = Depends(get_db)):
    try:
        return AcademicService(db).get_ai_recommendation(oneri_id)
    except (NotFoundError, ConflictError, ValidationDomainError) as exc:
        raise _handle_domain_error(exc) from exc


@router.patch(
    "/ai/recommendations/{oneri_id}/decision",
    response_model=AIRecommendationHistoryRead,
)
def update_ai_recommendation_decision(
    oneri_id: DbId,
    payload: AIRecommendationDecisionUpdate,
    db: Session = Depends(get_db),
):
    try:
        return AcademicService(db).update_ai_recommendation_decision(
            oneri_id=oneri_id,
            durum=payload.durum,
        )
    except (NotFoundError, ConflictError, ValidationDomainError) as exc:
        raise _handle_domain_error(exc) from exc
