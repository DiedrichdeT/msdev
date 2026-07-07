"""Orderuitvoering. Enige route van goedgekeurd voorstel naar broker.

Volgorde is bindend:
  1. require_trading_mode() — paper-lockout (safety.py)
  2. voorstel moet status approved hebben (menselijke goedkeuring)
  3. HER-TOETSING door de risk-engine tegen de actuele portefeuille en koers —
     een goedkeuring kan verouderd zijn (andere voorstellen zijn intussen
     uitgevoerd, koersen zijn ververst). Faalt de her-toetsing, dan wordt het
     voorstel alsnog rejected_risk en gaat er níéts naar de broker.
  4. audit-event 'order_submitted' wordt gecommit vóór de broker-call, zodat
     elke orderpoging vastligt, ook als de call daarna onverwacht faalt.
  5. order plaatsen, fill verwerken (cash in EUR), alles auditen.
"""
import logging

from sqlalchemy.orm import Session

from app.audit.log import record
from app.broker.base import OrderResult
from app.broker.ibkr import IBKRBroker
from app.broker.safety import require_trading_mode
from app.broker.sim import SimBroker
from app.config import get_settings
from app.models import Order, Proposal, ProposalStatus, utcnow
from app.portfolio import (
    MissingFxRateError,
    apply_fill,
    build_portfolio_state,
    latest_price,
    to_eur,
)
from app.risk.engine import RiskLimits, evaluate_proposal
from app.watchlist import load_watchlist

logger = logging.getLogger(__name__)


def _recheck_risk(db: Session, proposal: Proposal) -> tuple[bool, str]:
    """Draai de risk-engine opnieuw tegen de actuele stand. Geeft (akkoord, uitleg)."""
    settings = get_settings()
    item = next((i for i in load_watchlist() if i.symbol == proposal.symbol), None)
    price = latest_price(db, proposal.symbol)
    try:
        price_eur = to_eur(db, price, item.currency) if price is not None and item else None
    except MissingFxRateError as exc:
        return False, str(exc)
    result = evaluate_proposal(
        action=proposal.action,
        symbol=proposal.symbol,
        quantity=proposal.quantity,
        price=price_eur,
        sector=item.sector if item else None,
        state=build_portfolio_state(db),
        limits=RiskLimits(
            max_position_pct=settings.risk_max_position_pct,
            max_sector_pct=settings.risk_max_sector_pct,
        ),
        watchlist={i.symbol for i in load_watchlist()},
    )
    return result.approved, result.summary()


def execute_proposal(db: Session, proposal: Proposal) -> Order:
    settings = get_settings()
    mode = require_trading_mode(settings)

    if proposal.status != ProposalStatus.approved:
        raise ValueError(f"voorstel {proposal.id} heeft status {proposal.status.value}, niet approved")

    # Her-toetsing tegen actuele portefeuille en koers (goedkeuring kan verouderd zijn).
    approved, summary = _recheck_risk(db, proposal)
    if not approved:
        proposal.status = ProposalStatus.rejected_risk
        proposal.risk_notes = "Her-toetsing bij uitvoering: " + summary
        record(
            db, "risk_recheck_failed", "risk",
            f"voorstel {proposal.id} ({proposal.symbol}) bij uitvoering alsnog geblokkeerd: {summary}",
            entity_type="proposal", entity_id=str(proposal.id),
        )
        db.commit()
        return_order = Order(
            proposal_id=proposal.id, symbol=proposal.symbol, side=proposal.action,
            quantity=proposal.quantity, status="rejected", broker_backend="-",
            trading_mode=mode, detail="geblokkeerd door risk-hertoetsing; geen order geplaatst",
        )
        db.add(return_order)
        db.commit()
        return return_order

    currency = next((i.currency for i in load_watchlist() if i.symbol == proposal.symbol), "EUR")
    broker = IBKRBroker(settings) if settings.broker_backend == "ibkr" else SimBroker(db)

    # Orderpoging vastleggen VOORDAT de broker wordt aangeroepen.
    record(
        db, "order_submitted", "broker",
        f"{proposal.action} {proposal.quantity} {proposal.symbol} via {broker.name} ({mode})",
        entity_type="proposal", entity_id=str(proposal.id),
    )
    db.commit()

    try:
        result: OrderResult = broker.place_market_order(proposal.symbol, proposal.action, proposal.quantity, currency)
    except Exception as exc:  # broker-fout mag nooit de administratie/audit laten verdwijnen
        logger.exception("broker-call voor voorstel %s faalde", proposal.id)
        result = OrderResult(status="error", detail=f"onverwachte broker-fout: {exc}")

    order = Order(
        proposal_id=proposal.id,
        symbol=proposal.symbol,
        side=proposal.action,
        quantity=proposal.quantity,
        fill_price=result.fill_price,
        status=result.status,
        broker_backend=broker.name,
        trading_mode=mode,
        broker_order_id=result.broker_order_id,
        detail=result.detail,
    )
    db.add(order)

    if result.status == "filled" and result.fill_price is not None:
        apply_fill(db, proposal.symbol, proposal.action, proposal.quantity, result.fill_price, currency)
        proposal.status = ProposalStatus.executed
        proposal.executed_at = utcnow()
        record(
            db, "order_filled", "broker",
            f"{proposal.action} {proposal.quantity} {proposal.symbol} gevuld @ {result.fill_price} {currency}",
            entity_type="order", entity_id=str(proposal.id),
            payload={"fill_price": result.fill_price, "currency": currency, "broker": broker.name, "mode": mode},
        )
    else:
        proposal.status = ProposalStatus.failed
        record(
            db, "order_failed", "broker",
            f"order voor voorstel {proposal.id} mislukt: {result.detail}",
            entity_type="proposal", entity_id=str(proposal.id),
        )
    db.commit()
    return order
