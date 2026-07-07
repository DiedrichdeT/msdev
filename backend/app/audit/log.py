"""Audit trail: elk voorstel, elke beslissing en elke orderpoging wordt vastgelegd.

Schrijf via record() zodat elk event dezelfde vorm heeft en doorzoekbaar is
via GET /api/audit (filter op event_type, entity en vrije tekst).
"""
from sqlalchemy.orm import Session

from app.models import AuditEvent


def record(
    db: Session,
    event_type: str,
    actor: str,
    message: str,
    entity_type: str = "",
    entity_id: str = "",
    payload: dict | None = None,
) -> AuditEvent:
    event = AuditEvent(
        event_type=event_type,
        actor=actor,
        message=message,
        entity_type=entity_type,
        entity_id=str(entity_id),
        payload=payload or {},
    )
    db.add(event)
    db.flush()
    return event
