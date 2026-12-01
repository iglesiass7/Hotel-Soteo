"""Hotel Soteo AI · backend FastAPI."""
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import admin, agent, checkout, reception, staff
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

for r in (agent.router, checkout.router, staff.router, reception.router, admin.router):
    app.include_router(r)


@app.get("/health", tags=["sistema"])
def health():
    return {"status": "ok", "email_mode": settings.email_mode, "flights_mode": settings.flights_mode}
