"""
P3-06 — Wireframe ve Ekran Akışı (Sümeyye)

Tarayıcıda açılabilen, sade (gri kutulu) prototip ekranlar.
- Veri: docs/data/sentetik_test_verisi.json (P3-03) — gerçek öğrenci verisi yok (NFR-03).
- Kural uyarıları: app.rules.validator (P3-10) çağrılarak üretilir; AI kullanılmaz (FR-05).
- AI önerisi: henüz servis yok (P3-13); örnek/sabit içerik gösterilir.

Bu ekranlar 2. haftada (P3-09) ve 3. haftada (P3-14) gerçek veri tabanı / API ile bağlanacaktır.
"""

import json
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.ai.advisor import ADVISORY_NOTICE
from app.config import settings
from app.rules.validator import validate_term_plan

APP_DIR = Path(__file__).resolve().parent.parent
DATA_FILE = APP_DIR.parent / "docs" / "data" / "sentetik_test_verisi.json"

templates = Jinja2Templates(directory=str(APP_DIR / "templates"))
router = APIRouter(prefix="/wireframe", tags=["wireframe"], include_in_schema=False)

# Ekran akışında gösterilen sıra: (adres, menü adı, ilgili kullanıcı hikâyesi)
SCREENS = [
    ("pano", "Öğrenci Panosu", "US-01"),
    ("gecmis", "Akademik Geçmiş", "US-01"),
    ("plan", "Dönem Planı", "US-01, US-02"),
    ("oneri", "AI Önerisi", "US-03, US-04"),
    ("danisman", "Danışman Görünümü", "US-05"),
]

DEMO_STUDENT = "ogrenci_01"
# Örnek taslak plan: BIL202 ve SEC201 aynı saatte (SAL-13:00) → çakışma örneği (K-04)
DEMO_PLAN = ["BIL201", "BIL202", "BIL204", "SEC201"]


def _load_data() -> dict:
    with DATA_FILE.open(encoding="utf-8") as f:
        return json.load(f)


def _student_bundle(data: dict, takma_ad: str) -> dict:
    catalog = {d["kod"]: d for d in data["dersler"]}
    student = next(o for o in data["ogrenciler"] if o["takma_ad"] == takma_ad)
    records = [
        {**r, "ders": catalog.get(r["ders_kodu"], {})}
        for r in data["ders_kayitlari"]
        if r["ogrenci_takma_ad"] == takma_ad
    ]
    completed = {
        r["ders_kodu"] for r in records if r["durum"] == "tamamlandi" and r["sonuc"] == "gecti"
    }
    completed_ects = sum(catalog[c]["akts"] for c in completed if c in catalog)
    return {
        "catalog": catalog,
        "student": student,
        "records": records,
        "completed": completed,
        "completed_ects": completed_ects,
    }


def _plan_view(bundle: dict, plan_codes: list[str]) -> dict:
    catalog = bundle["catalog"]
    result = validate_term_plan(
        selected_course_codes=plan_codes,
        completed_course_codes=bundle["completed"],
        course_catalog=catalog,
        max_ects=settings.max_ects_per_term,
    )
    # Çakışma (K-04) henüz kural motorunda yok; wireframe'de nasıl görüneceğini göstermek için
    # zaman dilimi eşleşmesini burada basitçe işaretliyoruz.
    seen: dict[str, str] = {}
    conflicts: list[str] = []
    for code in plan_codes:
        slot = catalog.get(code, {}).get("zaman_dilimi")
        if slot and slot in seen:
            conflicts.append(f"Zaman çakışması ({slot}): {seen[slot]} ve {code}")
        elif slot:
            seen[slot] = code
    total = sum(catalog[c]["akts"] for c in plan_codes if c in catalog)
    return {
        "codes": plan_codes,
        "courses": [catalog[c] for c in plan_codes if c in catalog],
        "total_ects": total,
        "max_ects": settings.max_ects_per_term,
        "warnings": result.warnings + conflicts,
        "valid": result.valid and not conflicts,
    }


def _render(request: Request, name: str, active: str, **context) -> HTMLResponse:
    return templates.TemplateResponse(
        request=request,
        name=f"wireframes/{name}",
        context={"screens": SCREENS, "active": active, "notice": ADVISORY_NOTICE, **context},
    )


@router.get("/", response_class=HTMLResponse)
def wireframe_index(request: Request):
    return _render(request, "index.html", active="")


@router.get("/pano", response_class=HTMLResponse)
def wireframe_dashboard(request: Request):
    bundle = _student_bundle(_load_data(), DEMO_STUDENT)
    return _render(request, "pano.html", "pano", b=bundle, plan=_plan_view(bundle, DEMO_PLAN))


@router.get("/gecmis", response_class=HTMLResponse)
def wireframe_history(request: Request):
    bundle = _student_bundle(_load_data(), DEMO_STUDENT)
    return _render(request, "gecmis.html", "gecmis", b=bundle, plan=_plan_view(bundle, DEMO_PLAN))


@router.get("/plan", response_class=HTMLResponse)
def wireframe_plan(request: Request):
    bundle = _student_bundle(_load_data(), DEMO_STUDENT)
    return _render(request, "plan.html", "plan", b=bundle, plan=_plan_view(bundle, DEMO_PLAN))


@router.get("/oneri", response_class=HTMLResponse)
def wireframe_recommendation(request: Request, durum: str = "acik"):
    """durum=kapali → AI servisi ulaşılamaz (fallback) halini gösterir (US-04 / AC-06)."""
    bundle = _student_bundle(_load_data(), DEMO_STUDENT)
    suggested = ["BIL201", "BIL204", "SEC201"]
    return _render(
        request,
        "oneri.html",
        "oneri",
        b=bundle,
        ai_available=(durum != "kapali"),
        suggestion=_plan_view(bundle, suggested),
    )


@router.get("/danisman", response_class=HTMLResponse)
def wireframe_advisor(request: Request):
    data = _load_data()
    students = []
    for o in data["ogrenciler"]:
        bundle = _student_bundle(data, o["takma_ad"])
        students.append(bundle)
    selected = _student_bundle(data, DEMO_STUDENT)
    return _render(
        request,
        "danisman.html",
        "danisman",
        students=students,
        b=selected,
        plan=_plan_view(selected, DEMO_PLAN),
    )
