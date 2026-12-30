"""
P3-09 — Gerçek veri tabanına bağlı öğrenci ekranları (Sümeyye)

- Okuma: AcademicService (P3-08) → SQLAlchemy modelleri (P3-07).
- Yazma: tarayıcı, mevcut /api uçlarını çağırır; burada ikinci bir yazma yolu yoktur.
- Kurallar: app.rules.validator (P3-10) çağrılır, burada yeniden yazılmaz; AI kullanılmaz (FR-05).
"""

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.api.repository import NotFoundError
from app.api.service import AcademicService
from app.db.database import get_db
from app.rules.validator import get_completed_course_codes, validate_term_plan

templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))
router = APIRouter(tags=["ekranlar"], include_in_schema=False)
MAX_DB_ID = 2_147_483_647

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


def weekly_schedule(courses: list[dict], hours_from: list[dict] | None = None) -> list[dict]:
    """
    Dersleri saat satırları × gün sütunlarına yerleştirir; aynı hücrede birden çok ders çakışmadır.
    `hours_from` verilirse satırlar o derslerin saatleridir (seçim değişince tablo zıplamaz).
    """
    cells: dict[tuple[str, str], list[dict]] = {}
    for course in courses:
        parts = split_slot(course["zaman_dilimi"])
        if parts:
            cells.setdefault(parts, []).append(course)
    slots = (split_slot(c["zaman_dilimi"]) for c in (hours_from or courses))
    hours = sorted({slot[1] for slot in slots if slot})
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


def course_options(catalog: list[dict], history: dict) -> list[dict]:
    """
    Katalogdaki her dersi, tek başına seçilseydi ne olacağıyla birlikte döner:
    `uygun` (kurala takılmıyor ve şu an alınmıyor), `gecildi` ve kısa açıklama `ipucu`.
    """
    by_code = {c["kod"]: c for c in catalog}
    completed = set(history["tamamlanan_ders_kodlari"])
    in_progress = codes_with_status(history, "devam_ediyor")
    failed = codes_with_status(history, "basarisiz")
    options = []
    for course in catalog:
        code = course["kod"]
        violations = validate_term_plan([code], completed, by_code).violations
        # K-02 ihlalinin ders listesi: [seçilen ders, eksik ön koşul]
        missing = [v.courses[1] for v in violations if v.code == "K-02"]
        passed = any(v.code == "K-06" for v in violations)
        if passed:
            hint = "geçildi"
        elif code in in_progress:
            hint = "devam ediyor"
        elif missing:
            hint = f"önce {', '.join(missing)} geçilmeli"
        else:
            hint = "tekrar" if code in failed else ""
        options.append(
            {
                **course,
                "uygun": not violations and code not in in_progress,
                "gecildi": passed,
                "ipucu": hint,
            }
        )
    return options


def plan_summary(courses: list[dict], validation: dict, hours_from: list[dict] | None = None) -> dict:
    """_plan_ozet.html parçasının verisi; pano ve plan ekranı aynı özeti gösterir."""
    return {
        "dersler": courses,
        "toplam": validation["total_ects"],
        "sinir": validation["max_ects"],
        "gecerli": validation["valid"],
        "ihlaller": validation["violations"],
        "hafta": weekly_schedule(courses, hours_from),
        "gunler": DAYS,
    }


templates.env.filters["saat"] = slot_label
templates.env.filters["donem"] = term_label


def _render(request: Request, name: str, status_code: int = 200, **context) -> HTMLResponse:
    return templates.TemplateResponse(
        request=request,
        name=f"ekranlar/{name}",
        context=context,
        status_code=status_code,
        # Geri tuşu, kayıttan önceki eski planı önbellekten göstermesin.
        headers={"Cache-Control": "no-store"},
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
    ogrenci_id: int | None = Query(default=None, ge=1, le=MAX_DB_ID),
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
        ozet=plan_summary(plan["dersler"], plan["validation"]) if plan else None,
        eligible=[c for c in course_options(service.list_courses(), history) if c["uygun"]],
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
    ogrenci_id: int | None = Query(default=None, ge=1, le=MAX_DB_ID),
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


@router.get("/plan", response_class=HTMLResponse)
def term_plan(
    request: Request,
    ogrenci_id: int | None = Query(default=None, ge=1, le=MAX_DB_ID),
    donem_id: int | None = Query(default=None, ge=1, le=MAX_DB_ID),
    db: Session = Depends(get_db),
):
    service = AcademicService(db)
    who = _find_student(service, ogrenci_id)
    student = who["student"]
    if student is None:
        return _render_no_student(request, "plan", who)

    terms = sorted(service.list_terms(), key=term_key, reverse=True)
    term = next((t for t in terms if donem_id is None or t["id"] == donem_id), None)
    if term is None:
        return _render(
            request, "donem_yok.html", status_code=404 if terms else 200, active="plan", **who
        )

    plans = service.list_plans(student["id"], term["id"])
    plan = plans[0] if plans else None
    catalog = service.list_courses()
    codes = plan["ders_kodlari"] if plan else []
    validation = service.validate_plan(student["id"], codes, term_id=term["id"])

    return _render(
        request,
        "plan.html",
        active="plan",
        **who,
        terms=terms,
        term=term,
        plan=plan,
        selected=set(codes),
        courses=course_options(catalog, service.get_academic_history(student["id"])),
        ozet=plan_summary(plan["dersler"] if plan else [], validation, catalog),
    )


@router.get("/plan/ozet", response_class=HTMLResponse)
def term_plan_summary(
    request: Request,
    ogrenci_id: int = Query(ge=1, le=MAX_DB_ID),
    donem_id: int = Query(ge=1, le=MAX_DB_ID),
    ders: list[str] = Query(default=[]),
    db: Session = Depends(get_db),
):
    """Seçim değiştikçe tarayıcının istediği özet parçası; hiçbir şey kaydetmez."""
    service = AcademicService(db)
    try:
        validation = service.validate_plan(ogrenci_id, ders, term_id=donem_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    catalog = service.list_courses()
    chosen = [c for c in catalog if c["kod"] in ders]
    return _render(request, "_plan_ozet.html", ozet=plan_summary(chosen, validation, catalog))
