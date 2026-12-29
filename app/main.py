from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.ai.advisor import ADVISORY_NOTICE
from app.api.routes import router as api_router
from app.ui.screens import router as screens_router
from app.ui.wireframes import router as wireframe_router

BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(
    title="Proje 3 — AI Destekli Akademik Danışmanlık ve Ders Planlama Sistemi",
    version="0.1.0",
)

app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
app.include_router(api_router)
app.include_router(screens_router)
app.include_router(wireframe_router)


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"notice": ADVISORY_NOTICE},
    )


@app.get("/health")
def health():
    return {"status": "ok"}
