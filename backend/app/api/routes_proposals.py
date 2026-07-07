from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.audit.log import record
from app.broker.executor import execute_proposal
from app.broker.safety import TradingModeError
from app.db import get_db
from app.models import Order, Proposal, ProposalStatus, utcnow

router = APIRouter(prefix="/api/proposals", tags=["proposals"])


def _serialize(p: Proposal) -> dict:
    return {
        "id": p.id,
        "symbol": p.symbol,
        "action": p.action,
        "quantity": p.quantity,
        "time_horizon": p.time_horizon,
        "rationale": p.rationale,
        "confidence": p.confidence,
        "status": p.status.value,
        "risk_notes": p.risk_notes,
        "reference_price": p.reference_price,
        "model": p.model,
        "created_at": p.created_at.isoformat() if p.created_at else None,
        "decided_at": p.decided_at.isoformat() if p.decided_at else None,
        "executed_at": p.executed_at.isoformat() if p.executed_at else None,
    }


@router.get("")
def list_proposals(status: str | None = None, limit: int = 100, db: Session = Depends(get_db)):
    query = select(Proposal).order_by(Proposal.created_at.desc()).limit(min(limit, 500))
    if status:
        try:
            query = query.where(Proposal.status == ProposalStatus(status))
        except ValueError:
            raise HTTPException(400, f"onbekende status '{status}'")
    return [_serialize(p) for p in db.execute(query).scalars().all()]


@router.get("/{proposal_id}")
def get_proposal(proposal_id: int, db: Session = Depends(get_db)):
    proposal = db.get(Proposal, proposal_id)
    if proposal is None:
        raise HTTPException(404, "voorstel niet gevonden")
    data = _serialize(proposal)
    data["analysis_context"] = proposal.analysis_context
    orders = db.execute(select(Order).where(Order.proposal_id == proposal_id)).scalars().all()
    data["orders"] = [
        {
            "id": o.id, "status": o.status, "fill_price": o.fill_price,
            "broker_backend": o.broker_backend, "trading_mode": o.trading_mode,
            "detail": o.detail, "created_at": o.created_at.isoformat(),
        }
        for o in orders
    ]
    return data


@router.post("/{proposal_id}/approve")
def approve_proposal(proposal_id: int, db: Session = Depends(get_db)):
    """Menselijke goedkeuring: claim atomair, markeer approved en voer uit via de broker."""
    proposal = db.get(Proposal, proposal_id)
    if proposal is None:
        raise HTTPException(404, "voorstel niet gevonden")

    # Atomaire claim: alleen de eerste van gelijktijdige approve-requests wint.
    claimed = db.execute(
        update(Proposal)
        .where(Proposal.id == proposal_id, Proposal.status == ProposalStatus.pending_approval)
        .values(status=ProposalStatus.approved, decided_at=utcnow())
    ).rowcount
    if claimed != 1:
        db.rollback()
        raise HTTPException(409, f"voorstel heeft status {proposal.status.value}; alleen pending_approval kan worden goedgekeurd")

    record(db, "proposal_approved", "user",
           f"voorstel {proposal.id} ({proposal.symbol} {proposal.action} {proposal.quantity}) goedgekeurd door gebruiker",
           entity_type="proposal", entity_id=str(proposal.id))
    db.commit()
    db.refresh(proposal)

    try:
        order = execute_proposal(db, proposal)
    except TradingModeError as exc:
        proposal.status = ProposalStatus.failed
        record(db, "order_failed", "broker",
               f"uitvoering voorstel {proposal.id} geblokkeerd door trading-mode beveiliging: {exc}",
               entity_type="proposal", entity_id=str(proposal.id))
        db.commit()
        raise HTTPException(403, f"uitvoering geblokkeerd door trading-mode beveiliging: {exc}")
    return {"proposal": _serialize(proposal), "order_status": order.status, "fill_price": order.fill_price, "detail": order.detail}


@router.post("/{proposal_id}/reject")
def reject_proposal(proposal_id: int, db: Session = Depends(get_db)):
    proposal = db.get(Proposal, proposal_id)
    if proposal is None:
        raise HTTPException(404, "voorstel niet gevonden")
    if proposal.status != ProposalStatus.pending_approval:
        raise HTTPException(409, f"voorstel heeft status {proposal.status.value}; alleen pending_approval kan worden afgewezen")
    proposal.status = ProposalStatus.rejected
    proposal.decided_at = utcnow()
    record(db, "proposal_rejected", "user", f"voorstel {proposal.id} ({proposal.symbol}) afgewezen door gebruiker",
           entity_type="proposal", entity_id=str(proposal.id))
    db.commit()
    return _serialize(proposal)
