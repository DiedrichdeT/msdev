import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import routes_admin, routes_audit, routes_portfolio, routes_proposals
from app.config import get_settings
from app.db import get_engine, get_sessionmaker
from app.models import Base, CashBalance, Instrument
from app.watchlist import load_watchlist

logging.basicConfig(level=logging.INFO)


def init_db() -> None:
    """Maak tabellen aan en seed instrumenten + startcash (idempotent)."""
    Base.metadata.create_all(get_engine())
    settings = get_settings()
    with get_sessionmaker()() as db:
        for item in load_watchlist():
            existing = db.get(Instrument, item.symbol)
            if existing is None:
                db.add(Instrument(symbol=item.symbol, name=item.name, sector=item.sector,
                                  region=item.region, currency=item.currency))
            else:
                existing.name, existing.sector = item.name, item.sector
                existing.region, existing.currency = item.region, item.currency
        if db.get(CashBalance, 1) is None:
            db.add(CashBalance(id=1, amount=settings.starting_cash, currency=settings.base_currency))
        db.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="AI Trading Advisor", lifespan=lifespan)

# Dashboard draait lokaal op een andere poort (Vite dev server / nginx).
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:8080"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(routes_portfolio.router)
app.include_router(routes_proposals.router)
app.include_router(routes_admin.router)
app.include_router(routes_audit.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
