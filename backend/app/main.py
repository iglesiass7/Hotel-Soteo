"""Hotel Soteo AI · backend FastAPI."""
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import admin, admin_views, agent, checkout, integrations, reception, staff
from .core.config import settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

app = FastAPI(
    title="Hotel Soteo AI",
    version="0.1.0",
    description="Backend de la demo: el agente conversa, FastAPI valida, decide y guarda. Hotel ficticio.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True, allow_methods=["*"], allow_headers=["*"],
)

for r in (agent.router, checkout.router, staff.router, reception.router, admin.router, admin_views.router,
          integrations.router):
    app.include_router(r)


@app.get("/health", tags=["sistema"])
def health():
    return {"status": "ok", "email_mode": settings.email_mode, "flights_mode": settings.flights_mode}


# ---------------------------------------------------------------- panel web (React compilado)
# Si existe frontend/dist (npm run build), el backend lo sirve en /panel/: así el túnel
# muestra panel + API con una sola URL. En desarrollo se usa `npm run dev` (Vite, puerto 5173).
from pathlib import Path  # noqa: E402

from fastapi.responses import FileResponse, RedirectResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

# Fuentes del sistema Soteo para la página pública de pago (sin depender de Google Fonts).
app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")

PANEL_DIR = Path(__file__).resolve().parents[2] / "frontend" / "dist"


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse("/panel/") if PANEL_DIR.exists() else {"service": "Hotel Soteo AI", "docs": "/docs"}


@app.get("/panel", include_in_schema=False)
@app.get("/panel/{path:path}", include_in_schema=False)
def panel(path: str = ""):
    if not PANEL_DIR.exists():
        return {"detail": "El panel no está compilado. Corré `npm run build` en frontend/ o usá `npm run dev`."}
    target = (PANEL_DIR / path).resolve()
    if path and target.is_file() and PANEL_DIR in target.parents:
        return FileResponse(target)
    return FileResponse(PANEL_DIR / "index.html")  # rutas del SPA
