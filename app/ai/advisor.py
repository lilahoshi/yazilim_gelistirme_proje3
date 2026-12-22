"""
P3-11 / P3-13 / P3-15 — AI Öneri Servisi ve Güvenli Hata Akışı (Leyla & İsmail)

AI önerileri yalnızca tavsiye niteliğindedir; akademik karar yerine geçmez (FR-07, NFR-05).
Servis ulaşılamaz olduğunda uygulama çökmeden güvenli uyarı döner (AC-06).
"""

from dataclasses import dataclass, field


ADVISORY_NOTICE = (
    "Bu çıktı yapay zekâ destekli bir öneridir; resmi akademik danışmanlık kararının yerine geçmez."
)


@dataclass
class AIRecommendation:
    available: bool
    summary: str
    rationale: str
    warnings: list[str] = field(default_factory=list)
    notice: str = ADVISORY_NOTICE


def generate_recommendation(student_goal: str, completed_courses: list[str]) -> AIRecommendation:
    # TODO (P3-13): Seçilen AI sağlayıcı çağrısı (Ollama / Gemini / OpenAI) + kural doğrulama entegrasyonu
    return AIRecommendation(
        available=False,
        summary="AI öneri servisi henüz yapılandırılmadı.",
        rationale=f"Hedef '{student_goal}' ve {len(completed_courses)} tamamlanan ders alındı; manuel planlama kullanılabilir.",
        warnings=["AI servisi pasif — manuel ders planlamaya devam edebilirsiniz."],
    )
