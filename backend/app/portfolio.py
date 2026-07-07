"""Portefeuillestand: posities + cash + actuele waardering op laatste slotkoersen."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CashBalance, PriceBar, Position
from app.risk.engine import PortfolioState
from app.watchlist import load_watchlist


def latest_price(db: Session, symbol: str) -> float | None:
    bar = db.execute(
        select(PriceBar).where(PriceBar.symbol == symbol).order_by(PriceBar.bar_date.desc()).limit(1)
    ).scalar_one_or_none()
    return bar.close if bar else None


def get_cash(db: Session) -> CashBalance:
    cash = db.get(CashBalance, 1)
    if cash is None:
        raise RuntimeError("cash_balance niet geïnitialiseerd; start de applicatie eerst")
    return cash


def build_portfolio_state(db: Session) -> PortfolioState:
    sectors = {i.symbol: i.sector for i in load_watchlist()}
    cash = get_cash(db)
    positions = db.execute(select(Position).where(Position.quantity > 0)).scalars().all()

    position_qty: dict[str, float] = {}
    position_values: dict[str, float] = {}
    sector_values: dict[str, float] = {}
    for pos in positions:
        price = latest_price(db, pos.symbol)
        value = pos.quantity * (price if price is not None else pos.avg_cost)
        position_qty[pos.symbol] = pos.quantity
        position_values[pos.symbol] = value
        sector = sectors.get(pos.symbol, "Onbekend")
        sector_values[sector] = sector_values.get(sector, 0.0) + value

    return PortfolioState(
        cash=cash.amount,
        position_qty=position_qty,
        position_values=position_values,
        sector_values=sector_values,
    )


def apply_fill(db: Session, symbol: str, side: str, quantity: int, fill_price: float) -> None:
    """Verwerk een gevulde order in posities en cash."""
    cash = get_cash(db)
    pos = db.get(Position, symbol)
    if side == "buy":
        cost = quantity * fill_price
        if pos is None:
            pos = Position(symbol=symbol, quantity=quantity, avg_cost=fill_price)
            db.add(pos)
        else:
            total_qty = pos.quantity + quantity
            pos.avg_cost = (pos.quantity * pos.avg_cost + cost) / total_qty
            pos.quantity = total_qty
        cash.amount -= cost
    else:  # sell — risk-engine garandeert quantity <= positie
        pos.quantity -= quantity
        cash.amount += quantity * fill_price
    db.flush()
