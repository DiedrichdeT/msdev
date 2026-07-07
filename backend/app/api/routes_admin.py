"""Triggers voor de data-pipeline en de analyse-engine, plus systeemstatus."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.analysis.engine import run_analysis
from app.broker.safety import TradingModeError, require_trading_mode
from app.config import get_settings
from app.data.ingest import run_pipeline
from app.db import get_db

router = APIRouter(prefix="/api/admin", tags=["admin"])


class RunRequest(BaseModel):
    symbols: list[str] | None = None


@router.post("/pipeline/run")
def pipeline_run(body: RunRequest | None = None, db: Session = Depends(get_db)):
    return run_pipeline(db, body.symbols if body else None)


@router.post("/analysis/run")
def analysis_run(body: RunRequest | None = None, db: Session = Depends(get_db)):
    return run_analysis(db, body.symbols if body else None)


@router.get("/status")
def status():
    settings = get_settings()
    try:
        mode = require_trading_mode(settings)
        mode_error = None
    except TradingModeError as exc:
        mode, mode_error = "geblokkeerd", str(exc)
    return {
        "trading_mode": mode,
        "trading_mode_error": mode_error,
        "broker_backend": settings.broker_backend,
        "anthropic_model": settings.anthropic_model,
        "anthropic_key_configured": bool(settings.anthropic_api_key),
        "risk_limits": {
            "max_position_pct": settings.risk_max_position_pct,
            "max_sector_pct": settings.risk_max_sector_pct,
            "leverage": "verboden (niet configureerbaar)",
            "short": "verboden (niet configureerbaar)",
        },
    }
