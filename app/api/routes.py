"""
P3-08 — CRUD ve Planlama API Uçları (Leyla)
"""

from fastapi import APIRouter

router = APIRouter(prefix="/api", tags=["api"])


@router.get("/status")
def api_status():
    return {
        "module": "proje3-api",
        "status": "ready",
        "message": "CRUD ve planlama uçları 2. haftada (P3-08) eklenecektir.",
    }
