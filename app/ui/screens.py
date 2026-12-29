"""
P3-09 — Gerçek veri tabanına bağlı öğrenci ekranları (Sümeyye)

- Okuma: AcademicService (P3-08) → SQLAlchemy modelleri (P3-07).
- Yazma: tarayıcı, mevcut /api uçlarını çağırır; burada ikinci bir yazma yolu yoktur.
- Kurallar: app.rules.validator (P3-10) çağrılır, burada yeniden yazılmaz; AI kullanılmaz (FR-05).
"""

from pathlib import Path

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.api.repository import NotFoundError
from app.api.service import AcademicService
from app.db.database import get_db
from app.rules.validator import validate_term_plan

templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))
router = APIRouter(tags=["ekranlar"], include_in_schema=False)

# `yil` akademik yılın başlangıcıdır: 2025 güz, bahar ve yaz aynı 2025-2026 yılına aittir.
TERM_ORDER = {"guz": 0, "bahar": 1, "yaz": 2}
TERM_NAMES = {"guz": "Güz", "bahar": "Bahar", "yaz": "Yaz"}
DAYS = [
    ("PZT", "Pazartesi", "Pzt"),
    ("SAL", "Salı", "Sal"),
    ("CAR", "Çarşamba", "Çar"),
    ("PER", "Perşembe", "Per"),
    ("CUM", "Cuma", "Cum"),
]
DAY_NAMES = {code: name for code, name, _ in DAYS}


def term_label(term: dict) -> str:
    return f"{term['yil']}-{term['yil'] + 1} {TERM_NAMES[term['ad']]}"


def latest_term(terms: list[dict]) -> dict | None:
    return max(terms, key=lambda t: (t["yil"], TERM_ORDER[t["ad"]]), default=None)


def split_slot(slot: str | None) -> tuple[str, str] | None:
    """'PZT-09:00' → ('PZT', '09:00'); tanınmayan biçimde None."""
    day, sep, hour = (slot or "").strip().partition("-")
    return (day, hour) if sep and hour and day in DAY_NAMES else None


def slot_label(slot: str | None) -> str:
    parts = split_slot(slot)
    return f"{DAY_NAMES[parts[0]]} {parts[1]}" if parts else (slot or "Saati belirsiz")


def weekly_schedule(courses: list[dict]) -> list[dict]:
    """Dersleri saat satırları × gün sütunlarına yerleştirir; aynı hücrede birden çok ders çakışmadır."""
    cells: dict[tuple[str, str], list[dict]] = {}
    for course in courses:
        parts = split_slot(course["zaman_dilimi"])
        if parts:
            cells.setdefault(parts, []).append(course)
    hours = sorted({hour for _, hour in cells})
    return [
        {"saat": hour, "gunler": [cells.get((code, hour), []) for code, _, _ in DAYS]}
        for hour in hours
    ]


def eligible_courses(catalog: list[dict], history: dict) -> list[dict]:
    """Tek başına seçildiğinde hiçbir kurala takılmayan ve şu an alınmayan dersler."""
    by_code = {c["kod"]: c for c in catalog}
    completed = set(history["tamamlanan_ders_kodlari"])
    in_progress = {r["ders_kodu"] for r in history["kayitlar"] if r["durum"] == "devam_ediyor"}
    failed = {r["ders_kodu"] for r in history["kayitlar"] if r["durum"] == "basarisiz"}
    return [
        {**course, "tekrar": course["kod"] in failed}
        for course in catalog
        if course["kod"] not in in_progress
        and validate_term_plan([course["kod"]], completed, by_code).valid
    ]


templates.env.filters["saat"] = slot_label
templates.env.filters["donem"] = term_label


def _render(request: Request, name: str, status_code: int = 200, **context) -> HTMLResponse:
    return templates.TemplateResponse(
        request=request, name=f"ekranlar/{name}", context=context, status_code=status_code
    )


@router.get("/pano", response_class=HTMLResponse)
def dashboard(
    request: Request,
    ogrenci_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
):
    service = AcademicService(db)
    students = service.list_students()
    if not students:
        return _render(request, "bos.html", students=[], student=None)
    try:
        student = service.get_student(students[0]["id"] if ogrenci_id is None else ogrenci_id)
    except NotFoundError:
        return _render(request, "bos.html", status_code=404, students=students, student=None)

    history = service.get_academic_history(student["id"])
    term = latest_term(service.list_terms())
    plans = service.list_plans(student["id"], term["id"]) if term else []
    plan = plans[0] if plans else None
    codes_by_status = {
        status: {r["ders_kodu"] for r in history["kayitlar"] if r["durum"] == status}
        for status in ("devam_ediyor", "basarisiz")
    }
    completed = set(history["tamamlanan_ders_kodlari"])

    return _render(
        request,
        "pano.html",
        students=students,
        student=student,
        term=term,
        plan=plan,
        days=DAYS,
        schedule=weekly_schedule(plan["dersler"]) if plan else [],
        eligible=eligible_courses(service.list_courses(), history),
        stats=[
            (history["tamamlanan_akts"], "AKTS tamamlandı"),
            (len(completed), "ders geçildi"),
            (len(codes_by_status["devam_ediyor"] - completed), "ders sürüyor"),
            (len(codes_by_status["basarisiz"] - completed), "ders tekrar edilecek"),
        ],
    )
