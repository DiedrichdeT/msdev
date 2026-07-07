from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import AuditEvent

router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.get("")
def search_audit(
    event_type: str | None = None,
    actor: str | None = None,
    entity_id: str | None = None,
    q: str | None = None,
    limit: int = 200,
    db: Session = Depends(get_db),
):
    """Doorzoekbare audit-trail: filter op type, actor, entiteit of vrije tekst."""
    query = select(AuditEvent).order_by(AuditEvent.ts.desc()).limit(min(limit, 1000))
    if event_type:
        query = query.where(AuditEvent.event_type == event_type)
    if actor:
        query = query.where(AuditEvent.actor == actor)
    if entity_id:
        query = query.where(AuditEvent.entity_id == entity_id)
    if q:
        query = query.where(AuditEvent.message.ilike(f"%{q}%"))
    return [
        {
            "id": e.id,
            "ts": e.ts.isoformat(),
            "event_type": e.event_type,
            "actor": e.actor,
            "entity_type": e.entity_type,
            "entity_id": e.entity_id,
            "message": e.message,
            "payload": e.payload,
        }
        for e in db.execute(query).scalars().all()
    ]
