"""Orderuitvoering. Enige route van goedgekeurd voorstel naar broker.

Volgorde is bindend:
  1. require_trading_mode() — paper-lockout (safety.py)
  2. voorstel moet status approved hebben (menselijke goedkeuring)
  3. order plaatsen, fill verwerken in portefeuille, alles auditen
"""
from sqlalchemy.orm import Session

from app.audit.log import record
from app.broker.base import OrderResult
from app.broker.ibkr import IBKRBroker
from app.broker.safety import require_trading_mode
from app.broker.sim import SimBroker
from app.config import get_settings
from app.models import Order, Proposal, ProposalStatus, utcnow
from app.portfolio import apply_fill
from app.watchlist import load_watchlist


def execute_proposal(db: Session, proposal: Proposal) -> Order:
    settings = get_settings()
    mode = require_trading_mode(settings)

    if proposal.status != ProposalStatus.approved:
        raise ValueError(f"voorstel {proposal.id} heeft status {proposal.status.value}, niet approved")

    currency = next((i.currency for i in load_watchlist() if i.symbol == proposal.symbol), "EUR")
    broker = IBKRBroker(settings) if settings.broker_backend == "ibkr" else SimBroker(db)

    record(
        db, "order_submitted", "broker",
        f"{proposal.action} {proposal.quantity} {proposal.symbol} via {broker.name} ({mode})",
        entity_type="proposal", entity_id=str(proposal.id),
    )
    result: OrderResult = broker.place_market_order(proposal.symbol, proposal.action, proposal.quantity, currency)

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
        apply_fill(db, proposal.symbol, proposal.action, proposal.quantity, result.fill_price)
        proposal.status = ProposalStatus.executed
        proposal.executed_at = utcnow()
        record(
            db, "order_filled", "broker",
            f"{proposal.action} {proposal.quantity} {proposal.symbol} gevuld @ {result.fill_price}",
            entity_type="order", entity_id=str(proposal.id),
            payload={"fill_price": result.fill_price, "broker": broker.name, "mode": mode},
        )
    else:
        proposal.status = ProposalStatus.failed
        record(
            db, "order_failed", "broker",
            f"order voor voorstel {proposal.id} mislukt: {result.detail}",
            entity_type="proposal", entity_id=str(proposal.id),
        )
    db.flush()
    return order
