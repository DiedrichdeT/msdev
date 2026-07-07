from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Position
from app.portfolio import build_portfolio_state, get_cash, latest_price
from app.watchlist import load_watchlist

router = APIRouter(prefix="/api/portfolio", tags=["portfolio"])


@router.get("")
def get_portfolio(db: Session = Depends(get_db)):
    watchlist = {i.symbol: i for i in load_watchlist()}
    state = build_portfolio_state(db)
    cash = get_cash(db)
    positions = db.execute(select(Position).where(Position.quantity > 0)).scalars().all()
    total = state.total_value

    rows = []
    for pos in positions:
        item = watchlist.get(pos.symbol)
        price = latest_price(db, pos.symbol)
        value = state.position_values.get(pos.symbol, 0.0)
        rows.append({
            "symbol": pos.symbol,
            "name": item.name if item else pos.symbol,
            "sector": item.sector if item else "Onbekend",
            "quantity": pos.quantity,
            "avg_cost": round(pos.avg_cost, 2),
            "last_price": price,
            "market_value": round(value, 2),
            "weight_pct": round(value / total * 100, 2) if total else 0,
            "unrealized_pnl": round(value - pos.quantity * pos.avg_cost, 2),
        })
    rows.sort(key=lambda r: -r["market_value"])
    return {
        "cash": round(cash.amount, 2),
        "currency": cash.currency,
        "total_value": round(total, 2),
        "positions": rows,
        "sector_weights": {
            s: round(v / total * 100, 2) if total else 0 for s, v in state.sector_values.items()
        },
    }


@router.get("/watchlist")
def get_watchlist(db: Session = Depends(get_db)):
    return [
        {
            "symbol": i.symbol,
            "name": i.name,
            "sector": i.sector,
            "region": i.region,
            "currency": i.currency,
            "last_price": latest_price(db, i.symbol),
        }
        for i in load_watchlist()
    ]
