"""
P3-11 / P3-13 — AI Öneri Servisi, Deterministik Doğrulama ve Güvenli Hata Akışı (Leyla Kurt)

`docs/P3-11_AI_TASARIM_VE_SOZLESME.md` sözleşmesini uygular:
- Yalnızca anonim/asgari alanlar AI'ye gönderilir (`NFR-03`).
- `AI_PROVIDER=mock` (geliştirme/CI) ve `AI_PROVIDER=ollama` (`qwen2.5:3b`) desteklenir.
- Her AI çıktısı kullanıcıya dönmeden önce `app/rules/validator.py` deterministik kural
  motorundan (`K-01` – `K-06`) geçirilir (`AC-05`, `NFR-04`).
- Bağlantı hatası, zaman aşımı, 16 KB üzeri yanıt, bozuk JSON veya boş öneri durumlarında
  HTTP 500 üretilmeden güvenli fallback yanıtı döner (`AC-06`, `NFR-05`).
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.config import settings
from app.rules.validator import _extract_prerequisites, validate_term_plan

ADVISORY_NOTICE = (
    "Bu çıktı yapay zekâ destekli bir öneridir; resmi akademik danışmanlık kararının yerine geçmez."
)

DEFAULT_MODEL = "qwen2.5:3b"
MAX_RESPONSE_BYTES = 16 * 1024
DEFAULT_NUM_PREDICT = 512
DEFAULT_TEMPERATURE = 0.2

SYSTEM_PROMPT = (
    "Sen üniversite öğrencileri için Türkçe çalışan bir akademik ders planlama asistanısın.\n"
    "Kurallar:\n"
    '1. Yalnızca sana verilen "aday_katalog" listesindeki ders kodlarını öner; '
    "katalogda olmayan hiçbir ders kodu üretme.\n"
    '2. "tamamlanan_dersler" listesindeki dersleri tekrar önerme.\n'
    '3. Önerdiğin derslerin toplam AKTS değeri "max_akts" sınırını aşmamalıdır.\n'
    '4. Ön koşulu "tamamlanan_dersler" içinde bulunmayan dersleri önerme.\n'
    '5. Aynı "zaman_dilimi" değerine sahip iki dersi birlikte önerme.\n'
    "6. Yanıtını SADECE geçerli bir JSON nesnesi olarak ver; markdown kod bloğu veya "
    "ek açıklama ekleme.\n"
    '7. Çıktı şeması: {"ozet": str, "genel_gerekce": str, '
    '"onerilen_dersler": [{"kod": str, "gerekce": str}]}'
)

USER_PROMPT_TEMPLATE = (
    "Öğrenci hedefi: {hedef}\n"
    "Sınıf seviyesi: {seviye}\n"
    "Hedef dönem: {yil} {donem_ad} (Maksimum AKTS: {max_akts})\n"
    "Tamamlanan ders kodları: {tamamlanan_dersler}\n"
    "Aday ders kataloğu (JSON):\n"
    "{aday_katalog_json}\n\n"
    "Yukarıdaki kısıtlara uyarak bu öğrenci için en uygun dönem ders önerisini "
    "JSON formatında üret."
)

_GOAL_KEYWORDS: dict[str, tuple[str, ...]] = {
    "BIL201": ("veri", "yapay", "algoritma", "yazilim", "siber", "mobil"),
    "BIL202": ("veri", "yapay", "yazilim", "web", "sql"),
    "BIL204": ("veri", "yapay", "algoritma", "matematik"),
    "BIL301": ("algoritma", "veri", "yapay", "yazilim"),
    "BIL302": ("yazilim", "web", "mobil", "proje"),
    "BIL305": ("veri", "yapay", "makine", "ai"),
    "BIL308": ("siber", "guvenlik", "ag"),
    "BIL401": ("bitirme", "proje", "yazilim"),
}


@dataclass
class AIRecommendation:
    """Eski arayüzle geriye dönük uyumluluk için hafif veri sınıfı."""

    available: bool
    summary: str
    rationale: str
    warnings: list[str] = field(default_factory=list)
    notice: str = ADVISORY_NOTICE


def _normalize_text(value: str) -> str:
    return (
        value.replace("İ", "i")
        .replace("I", "ı")
        .lower()
        .translate(str.maketrans("ğüşöçı", "gusoci"))
    )


def build_ai_payload(
    *,
    student_goal: str | None,
    student_level: int,
    term_year: int,
    term_name: str,
    max_ects: int,
    completed_courses: Iterable[str],
    course_catalog: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    """
    AI sağlayıcıya gönderilecek asgari ve anonim yükü (AIRequestPayload) oluşturur.
    `ogrenci_id`, `takma_ad`, `plan_id` veya hiçbir kişisel veri alanı içermez (NFR-03).
    """
    completed_list = sorted({c.strip().upper() for c in completed_courses if c and c.strip()})
    aday_katalog: list[dict[str, Any]] = []
    for code in sorted(course_catalog.keys()):
        course = course_catalog[code]
        aday_katalog.append(
            {
                "kod": str(course.get("kod", code)).strip().upper(),
                "ad": str(course.get("ad", "")),
                "akts": int(course.get("akts", 0)),
                "onkosullar": _extract_prerequisites(course),
                "zaman_dilimi": course.get("zaman_dilimi"),
            }
        )
    return {
        "hedef": (student_goal or "Genel Akademik Gelişim").strip(),
        "seviye": int(student_level),
        "donem": {
            "yil": int(term_year),
            "ad": str(term_name).strip().lower(),
            "max_akts": int(max_ects),
        },
        "tamamlanan_dersler": completed_list,
        "aday_katalog": aday_katalog,
    }


def _fallback_response(
    *,
    provider: str,
    model_surumu: str,
    summary: str,
    warning: str,
    max_ects: int = 30,
) -> dict[str, Any]:
    return {
        "available": False,
        "provider": provider,
        "model_surumu": model_surumu,
        "ozet": summary,
        "gerekce": "Manuel ders planlama ve deterministik kural doğrulaması kesintisiz devam ediyor.",
        "onerilen_dersler": [],
        "toplam_akts": 0,
        "akts_uygun": max_ects >= 0,
        "kural_gecerli": False,
        "uyarilar": [warning],
        "elenen_kodlar": [],
        "notice": ADVISORY_NOTICE,
    }


def _generate_mock_raw_json(payload: dict[str, Any]) -> str:
    """Ollama kurulu olmayan ortamlar/CI için deterministik mock JSON yanıtı üretir."""
    goal_norm = _normalize_text(payload["hedef"])
    completed = set(payload["tamamlanan_dersler"])
    max_akts = int(payload["donem"]["max_akts"])

    eligible: list[tuple[int, dict[str, Any]]] = []
    for course in payload["aday_katalog"]:
        code = course["kod"]
        if code in completed:
            continue
        if any(prereq not in completed for prereq in course["onkosullar"]):
            continue
        keywords = _GOAL_KEYWORDS.get(code, ())
        score = sum(1 for kw in keywords if kw in goal_norm)
        eligible.append((score, course))

    eligible.sort(key=lambda item: (-item[0], item[1]["kod"]))

    selected: list[dict[str, str]] = []
    used_slots: set[str] = set()
    total_ects = 0

    for score, course in eligible:
        if len(selected) >= 4:
            break
        slot = course.get("zaman_dilimi")
        if slot and slot in used_slots:
            continue
        akts = int(course["akts"])
        if total_ects + akts > max_akts:
            continue
        reason = (
            f"'{payload['hedef']}' hedefinizle doğrudan ilişkili olduğu için önerildi."
            if score > 0
            else f"{course['ad']} dersi ön koşulları tamamlandığı için dönem dengesine uygundur."
        )
        selected.append({"kod": course["kod"], "gerekce": reason})
        total_ects += akts
        if slot:
            used_slots.add(slot)

    return json.dumps(
        {
            "ozet": (
                f"{payload['hedef']} hedefiniz doğrultusunda "
                f"{len(selected)} uygun ders ({total_ects} AKTS) önerildi."
                if selected
                else "Mevcut katalog ve ön koşul kısıtlarıyla önerilecek yeni ders bulunamadı."
            ),
            "genel_gerekce": (
                f"{len(completed)} tamamlanan dersiniz ve {max_akts} AKTS sınırı dikkate alınarak "
                "ön koşulları sağlanan, çakışmasız bir öneri seti hazırlandı."
            ),
            "onerilen_dersler": selected,
        },
        ensure_ascii=False,
    )


def _call_ollama(
    payload: dict[str, Any],
    *,
    model: str,
    base_url: str,
    timeout_seconds: int,
    http_client: httpx.Client | None = None,
) -> str:
    user_prompt = USER_PROMPT_TEMPLATE.format(
        hedef=payload["hedef"],
        seviye=payload["seviye"],
        yil=payload["donem"]["yil"],
        donem_ad=payload["donem"]["ad"],
        max_akts=payload["donem"]["max_akts"],
        tamamlanan_dersler=json.dumps(payload["tamamlanan_dersler"], ensure_ascii=False),
        aday_katalog_json=json.dumps(payload["aday_katalog"], ensure_ascii=False),
    )
    url = f"{base_url.rstrip('/')}/api/chat"
    body = {
        "model": model,
        "stream": False,
        "format": "json",
        "options": {
            "temperature": DEFAULT_TEMPERATURE,
            "num_predict": DEFAULT_NUM_PREDICT,
        },
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
    }

    owns_client = http_client is None
    client = http_client or httpx.Client(timeout=timeout_seconds)
    try:
        resp = client.post(url, json=body, timeout=timeout_seconds)
        resp.raise_for_status()
        if len(resp.content) > MAX_RESPONSE_BYTES:
            raise ValueError(f"AI yanıt boyutu sınırı aşıldı ({len(resp.content)} > {MAX_RESPONSE_BYTES} byte).")
        data = resp.json()
    finally:
        if owns_client:
            client.close()

    if isinstance(data, dict):
        message = data.get("message")
        if isinstance(message, dict) and isinstance(message.get("content"), str):
            return message["content"]
        if isinstance(data.get("response"), str):
            return data["response"]
    raise ValueError("Ollama yanıtında beklenen 'message.content' metni bulunamadı.")


def process_ai_raw_output(
    raw_content: str,
    *,
    provider: str,
    model_surumu: str,
    completed_courses: Iterable[str],
    course_catalog: Mapping[str, Mapping[str, Any]],
    max_ects: int,
) -> dict[str, Any]:
    """
    Ham JSON AI çıktısını ayrıştırır, katalog dışı (K-01) dersleri eler ve
    deterministik kural motoru (`validate_term_plan`) sonuçlarını ekler (AC-05).
    """
    if len(raw_content.encode("utf-8")) > MAX_RESPONSE_BYTES:
        return _fallback_response(
            provider=provider,
            model_surumu=model_surumu,
            summary="AI yanıtı boyut sınırını aştığı için işlenmedi.",
            warning="AI yanıtı 16 KB sınırını aştı. Manuel ders planlamaya devam edebilirsiniz.",
            max_ects=max_ects,
        )

    try:
        parsed = json.loads(raw_content)
    except (json.JSONDecodeError, TypeError):
        return _fallback_response(
            provider=provider,
            model_surumu=model_surumu,
            summary="AI yanıtı geçerli JSON formatında alınamadı.",
            warning="AI servisinden bozuk yanıt geldi. Manuel ders planlamaya devam edebilirsiniz.",
            max_ects=max_ects,
        )

    if not isinstance(parsed, dict):
        return _fallback_response(
            provider=provider,
            model_surumu=model_surumu,
            summary="AI yanıtı beklenen nesne formatında değil.",
            warning="AI yanıt şeması geçersiz. Manuel ders planlamaya devam edebilirsiniz.",
            max_ects=max_ects,
        )

    ozet = parsed.get("ozet")
    gerekce = parsed.get("genel_gerekce") or parsed.get("gerekce")
    raw_courses = parsed.get("onerilen_dersler")

    if not isinstance(ozet, str) or not isinstance(gerekce, str) or not isinstance(raw_courses, list):
        return _fallback_response(
            provider=provider,
            model_surumu=model_surumu,
            summary="AI yanıtı eksik alanlar içeriyor.",
            warning="AI yanıt şeması eksik olduğu için gösterilmedi. Manuel planlamaya devam edebilirsiniz.",
            max_ects=max_ects,
        )

    normalized_catalog = {str(k).strip().upper(): v for k, v in course_catalog.items()}
    completed_set = {c.strip().upper() for c in completed_courses if c and c.strip()}

    kept_courses: list[dict[str, Any]] = []
    kept_codes: list[str] = []
    eliminated_codes: list[str] = []
    extra_warnings: list[str] = []

    for item in raw_courses:
        if not isinstance(item, dict) or not isinstance(item.get("kod"), str):
            continue
        code = item["kod"].strip().upper()
        if not code:
            continue
        course_rationale = str(item.get("gerekce", "")).strip() or "Hedefinizle ilişkili ders önerisi."
        course = normalized_catalog.get(code)
        if course is None:
            if code not in eliminated_codes:
                eliminated_codes.append(code)
                extra_warnings.append(f"Katalog dışı ders elendi (K-01): {code}")
            continue
        prereqs = _extract_prerequisites(course)
        onkosul_uygun = all(p.upper() in completed_set for p in prereqs)
        kept_codes.append(code)
        kept_courses.append(
            {
                "kod": code,
                "ad": str(course.get("ad", code)),
                "akts": int(course.get("akts", 0)),
                "gerekce": course_rationale,
                "onkosul_uygun": onkosul_uygun,
            }
        )

    if not kept_courses:
        warnings = extra_warnings or ["Uygun ders önerisi üretilemedi, manuel planlama yapabilirsiniz."]
        return {
            "available": True,
            "provider": provider,
            "model_surumu": model_surumu,
            "ozet": ozet.strip() or "Uygun ders önerisi üretilemedi.",
            "gerekce": gerekce.strip(),
            "onerilen_dersler": [],
            "toplam_akts": 0,
            "akts_uygun": True,
            "kural_gecerli": False,
            "uyarilar": warnings,
            "elenen_kodlar": eliminated_codes,
            "notice": ADVISORY_NOTICE,
        }

    validation = validate_term_plan(
        selected_course_codes=kept_codes,
        completed_course_codes=completed_set,
        course_catalog=normalized_catalog,
        max_ects=max_ects,
    )
    all_warnings = extra_warnings + list(validation.warnings)
    akts_uygun = validation.total_ects <= int(max_ects)
    kural_gecerli = validation.valid and len(eliminated_codes) == 0

    return {
        "available": True,
        "provider": provider,
        "model_surumu": model_surumu,
        "ozet": ozet.strip(),
        "gerekce": gerekce.strip(),
        "onerilen_dersler": kept_courses,
        "toplam_akts": validation.total_ects,
        "akts_uygun": akts_uygun,
        "kural_gecerli": kural_gecerli,
        "uyarilar": all_warnings,
        "elenen_kodlar": eliminated_codes,
        "notice": ADVISORY_NOTICE,
    }


def recommend_courses(
    *,
    student_goal: str | None,
    student_level: int,
    term_year: int,
    term_name: str,
    max_ects: int,
    completed_courses: Iterable[str],
    course_catalog: Mapping[str, Mapping[str, Any]],
    provider: str | None = None,
    model: str | None = None,
    base_url: str | None = None,
    timeout_seconds: int | None = None,
    http_client: httpx.Client | None = None,
) -> dict[str, Any]:
    """
    Öğrenci profiline göre AI önerisi üretir ve deterministik kural motorundan geçirir.
    Hiçbir hata durumunda istisna fırlatmadan güvenli fallback JSON döner (AC-06).
    """
    active_provider = (provider if provider is not None else settings.ai_provider).strip().lower()
    active_model = (model if model is not None else settings.ai_model).strip() or DEFAULT_MODEL
    active_base_url = (base_url if base_url is not None else settings.ai_base_url).strip()
    active_timeout = int(
        timeout_seconds if timeout_seconds is not None else settings.ai_timeout_seconds
    )
    model_surumu = f"{active_provider}/{active_model}" if active_provider else "unknown"

    payload = build_ai_payload(
        student_goal=student_goal,
        student_level=student_level,
        term_year=term_year,
        term_name=term_name,
        max_ects=max_ects,
        completed_courses=completed_courses,
        course_catalog=course_catalog,
    )

    try:
        if active_provider == "mock":
            raw_content = _generate_mock_raw_json(payload)
        elif active_provider == "ollama":
            raw_content = _call_ollama(
                payload,
                model=active_model,
                base_url=active_base_url,
                timeout_seconds=active_timeout,
                http_client=http_client,
            )
        else:
            return _fallback_response(
                provider=active_provider or "unknown",
                model_surumu=model_surumu,
                summary="AI sağlayıcısı yapılandırılmadı.",
                warning=f"Desteklenmeyen AI sağlayıcısı: '{active_provider}'. Manuel planlamaya devam edebilirsiniz.",
                max_ects=max_ects,
            )
    except httpx.TimeoutException:
        return _fallback_response(
            provider=active_provider,
            model_surumu=model_surumu,
            summary="AI öneri servisi zaman aşımına uğradı.",
            warning=(
                f"AI servisi {active_timeout} saniye içinde yanıt vermedi. "
                "Manuel ders planlamaya devam edebilirsiniz."
            ),
            max_ects=max_ects,
        )
    except (httpx.ConnectError, httpx.HTTPError):
        return _fallback_response(
            provider=active_provider,
            model_surumu=model_surumu,
            summary="AI öneri servisi şu anda kullanılamıyor.",
            warning="AI öneri servisine ulaşılamadı. Manuel ders planlamaya devam edebilirsiniz.",
            max_ects=max_ects,
        )
    except (ValueError, json.JSONDecodeError):
        return _fallback_response(
            provider=active_provider,
            model_surumu=model_surumu,
            summary="AI yanıtı işlenemedi.",
            warning="AI yanıtı beklenen sınır veya formatta değil. Manuel ders planlamaya devam edebilirsiniz.",
            max_ects=max_ects,
        )

    return process_ai_raw_output(
        raw_content,
        provider=active_provider,
        model_surumu=model_surumu,
        completed_courses=completed_courses,
        course_catalog=course_catalog,
        max_ects=max_ects,
    )


def generate_recommendation(student_goal: str, completed_courses: list[str]) -> AIRecommendation:
    """Basit geriye dönük uyumlu sarmalayıcı."""
    result = recommend_courses(
        student_goal=student_goal,
        student_level=1,
        term_year=2026,
        term_name="guz",
        max_ects=settings.max_ects_per_term,
        completed_courses=completed_courses,
        course_catalog={},
    )
    return AIRecommendation(
        available=result["available"],
        summary=result["ozet"],
        rationale=result["gerekce"],
        warnings=result["uyarilar"],
        notice=result["notice"],
    )
