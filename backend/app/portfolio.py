"""Portefeuillestand: posities + cash + waardering in EUR op laatste slotkoersen.

Instrumenten noteren in hun eigen valuta (EUR of USD); cash en alle
risk-berekeningen zijn in EUR. USD-bedragen worden omgerekend met de laatst
bekende EURUSD-koers uit de pipeline (zie ADR-006). Ontbreekt die koers terwijl
er wel een niet-EUR bedrag omgerekend moet worden, dan is dat een harde fout —
liever blokkeren dan stil verkeerd rekenen.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CashBalance, FxRate, PriceBar, Position
from app.risk.engine import PortfolioState
from app.watchlist import load_watchlist


class MissingFxRateError(RuntimeError):
    pass


def latest_price(db: Session, symbol: str) -> float | None:
    bar = db.execute(
        select(PriceBar).where(PriceBar.symbol == symbol).order_by(PriceBar.bar_date.desc()).limit(1)
    ).scalar_one_or_none()
    return bar.close if bar else None


def latest_fx(db: Session, pair: str) -> float | None:
    row = db.execute(
        select(FxRate).where(FxRate.pair == pair).order_by(FxRate.rate_date.desc()).limit(1)
    ).scalar_one_or_none()
    return row.rate if row else None


def to_eur(db: Session, amount: float, currency: str) -> float:
    """Reken een bedrag om naar EUR. EURUSD is genoteerd als USD per 1 EUR."""
    if currency == "EUR":
        return amount
    if currency == "USD":
        rate = latest_fx(db, "EURUSD")
        if rate is None or rate <= 0:
            raise MissingFxRateError("geen EURUSD-koers beschikbaar; draai eerst de data-pipeline")
        return amount / rate
    raise MissingFxRateError(f"geen omrekenkoers voor valuta {currency}")


def get_cash(db: Session) -> CashBalance:
    cash = db.get(CashBalance, 1)
    if cash is None:
        raise RuntimeError("cash_balance niet geïnitialiseerd; start de applicatie eerst")
    return cash


def build_portfolio_state(db: Session) -> PortfolioState:
    items = {i.symbol: i for i in load_watchlist()}
    cash = get_cash(db)
    positions = db.execute(select(Position).where(Position.quantity > 0)).scalars().all()

    position_qty: dict[str, float] = {}
    position_values: dict[str, float] = {}
    sector_values: dict[str, float] = {}
    for pos in positions:
        item = items.get(pos.symbol)
        currency = item.currency if item else "EUR"
        price = latest_price(db, pos.symbol)
        value = to_eur(db, pos.quantity * (price if price is not None else pos.avg_cost), currency)
        position_qty[pos.symbol] = pos.quantity
        position_values[pos.symbol] = value
        sector = item.sector if item else "Onbekend"
        sector_values[sector] = sector_values.get(sector, 0.0) + value

    return PortfolioState(
        cash=cash.amount,
        position_qty=position_qty,
        position_values=position_values,
        sector_values=sector_values,
    )


def apply_fill(db: Session, symbol: str, side: str, quantity: int, fill_price: float, currency: str) -> None:
    """Verwerk een gevulde order in posities (native valuta) en cash (EUR).

    De invarianten hieronder mogen nooit falen — de risk-engine wordt vlak voor
    uitvoering opnieuw gedraaid. Falen ze toch, dan raisen we hard in plaats
    van stil een negatieve cash of shortpositie te administreren.
    """
    cash = get_cash(db)
    pos = db.get(Position, symbol)
    cost_eur = to_eur(db, quantity * fill_price, currency)
    if side == "buy":
        if cost_eur > cash.amount + 1e-6:
            raise RuntimeError(
                f"invariant geschonden: koop van {cost_eur:.2f} EUR overschrijdt cash {cash.amount:.2f} EUR"
            )
        if pos is None:
            pos = Position(symbol=symbol, quantity=quantity, avg_cost=fill_price)
            db.add(pos)
        else:
            total_qty = pos.quantity + quantity
            pos.avg_cost = (pos.quantity * pos.avg_cost + quantity * fill_price) / total_qty
            pos.quantity = total_qty
        cash.amount -= cost_eur
    else:  # sell
        if pos is None or pos.quantity < quantity:
            held = pos.quantity if pos else 0
            raise RuntimeError(
                f"invariant geschonden: verkoop van {quantity} {symbol} bij positie van {held:g}"
            )
        pos.quantity -= quantity
        cash.amount += cost_eur
    db.flush()
