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
from app.rules.validator import get_completed_course_codes, validate_term_plan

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
# Geçmiş ekranının filtreleri: (adresteki değer, filtre adı, satırdaki etiket)
HISTORY_STATUSES = [
    ("tamamlandi", "Tamamlanan", "Tamamlandı"),
    ("devam_ediyor", "Devam eden", "Devam ediyor"),
    ("basarisiz", "Başarısız", "Başarısız"),
    ("planlandi", "Planlanan", "Planlandı"),
]


def term_label(term: dict) -> str:
    return f"{term['yil']}-{term['yil'] + 1} {TERM_NAMES[term['ad']]}"


def term_key(term: dict) -> tuple[int, int]:
    return term["yil"], TERM_ORDER[term["ad"]]


def latest_term(terms: list[dict]) -> dict | None:
    return max(terms, key=term_key, default=None)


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


def record_status(record: dict) -> str:
    """Kaydın durumu; 'geçti' kararını kural motoru verir (ör. tamamlandı + FF başarısızdır)."""
    if record["durum"] == "devam_ediyor":
        return "devam_ediyor"
    return "tamamlandi" if get_completed_course_codes([record]) else "basarisiz"


def codes_with_status(history: dict, status: str) -> set[str]:
    return {r["ders_kodu"] for r in history["kayitlar"] if record_status(r) == status}


def history_by_term(records: list[dict], plans: list[dict], terms: list[dict]) -> list[dict]:
    """Ders kayıtlarını ve plandaki dersleri dönemlere ayırır; en yeni dönem başta, dönemsizler sonda."""
    rows: dict[int | None, list[dict]] = {}
    for r in records:
        rows.setdefault(r["donem_id"], []).append(
            {
                "kod": r["ders_kodu"],
                "ad": r["ders_adi"],
                "akts": r["akts"],
                "durum": record_status(r),
                "sonuc": r["sonuc"],
            }
        )
    recorded = {(r["donem_id"], r["ders_kodu"]) for r in records}
    for plan in plans:
        for c in plan["dersler"]:
            if (plan["donem_id"], c["kod"]) not in recorded:
                rows.setdefault(plan["donem_id"], []).append(
                    {**c, "durum": "planlandi", "sonuc": None}
                )

    ordered = [(t["id"], term_label(t)) for t in sorted(terms, key=term_key, reverse=True)]
    return [
        {
            "etiket": label,
            "dersler": rows[term_id],
            "gecilen_akts": sum(r["akts"] for r in rows[term_id] if r["durum"] == "tamamlandi"),
            "planlanan_akts": sum(r["akts"] for r in rows[term_id] if r["durum"] == "planlandi"),
        }
        for term_id, label in [*ordered, (None, "Dönemi belirtilmemiş")]
        if term_id in rows
    ]


def eligible_courses(catalog: list[dict], history: dict) -> list[dict]:
    """Tek başına seçildiğinde hiçbir kurala takılmayan ve şu an alınmayan dersler."""
    by_code = {c["kod"]: c for c in catalog}
    completed = set(history["tamamlanan_ders_kodlari"])
    in_progress = codes_with_status(history, "devam_ediyor")
    failed = codes_with_status(history, "basarisiz")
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


def _find_student(service: AcademicService, student_id: int | None) -> dict:
    """Seçili öğrenci (seçilmemişse ilki) ve üst çubuktaki liste; bulunamazsa student=None."""
    students = service.list_students()
    student = None
    if students:
        try:
            student = service.get_student(students[0]["id"] if student_id is None else student_id)
        except NotFoundError:
            pass
    return {"students": students, "student": student}


def _render_no_student(request: Request, active: str, who: dict) -> HTMLResponse:
    status_code = 404 if who["students"] else 200
    return _render(request, "bos.html", status_code=status_code, active=active, **who)


@router.get("/pano", response_class=HTMLResponse)
def dashboard(
    request: Request,
    ogrenci_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
):
    service = AcademicService(db)
    who = _find_student(service, ogrenci_id)
    student = who["student"]
    if student is None:
        return _render_no_student(request, "pano", who)

    history = service.get_academic_history(student["id"])
    term = latest_term(service.list_terms())
    plans = service.list_plans(student["id"], term["id"]) if term else []
    plan = plans[0] if plans else None
    completed = set(history["tamamlanan_ders_kodlari"])

    return _render(
        request,
        "pano.html",
        active="pano",
        **who,
        term=term,
        plan=plan,
        days=DAYS,
        schedule=weekly_schedule(plan["dersler"]) if plan else [],
        eligible=eligible_courses(service.list_courses(), history),
        stats=[
            (history["tamamlanan_akts"], "AKTS tamamlandı"),
            (len(completed), "ders geçildi"),
            (len(codes_with_status(history, "devam_ediyor") - completed), "ders sürüyor"),
            (len(codes_with_status(history, "basarisiz") - completed), "ders tekrar edilecek"),
        ],
    )


@router.get("/gecmis", response_class=HTMLResponse)
def academic_history(
    request: Request,
    ogrenci_id: int | None = Query(default=None),
    durum: str = Query(default=""),
    db: Session = Depends(get_db),
):
    service = AcademicService(db)
    who = _find_student(service, ogrenci_id)
    student = who["student"]
    if student is None:
        return _render_no_student(request, "gecmis", who)

    history = service.get_academic_history(student["id"])
    groups = history_by_term(
        history["kayitlar"], service.list_plans(student["id"]), service.list_terms()
    )
    all_rows = [row for group in groups for row in group["dersler"]]
    if durum not in {code for code, _, _ in HISTORY_STATUSES}:
        durum = ""  # tanınmayan filtre "Tümü" sayılır
    if durum:
        for group in groups:
            group["dersler"] = [r for r in group["dersler"] if r["durum"] == durum]

    return _render(
        request,
        "gecmis.html",
        active="gecmis",
        **who,
        completed_ects=history["tamamlanan_akts"],
        groups=[g for g in groups if g["dersler"]],
        filters=[("", "Tümü", len(all_rows))]
        + [
            (code, name, sum(r["durum"] == code for r in all_rows))
            for code, name, _ in HISTORY_STATUSES
        ],
        selected=durum,
        status_labels={code: label for code, _, label in HISTORY_STATUSES},
    )
