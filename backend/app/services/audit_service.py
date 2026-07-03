"""Audit trail. Every critical mutation calls write_audit — directly from
services for the primary action, and via the event bus for side effects."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.platform import AuditLog


def write_audit(
    db: Session,
    *,
    tenant_id: int,
    user_id: int | None,
    action: str,
    entity_type: str,
    entity_id: int | None = None,
    meta: dict | None = None,
) -> AuditLog:
    entry = AuditLog(
        tenant_id=tenant_id,
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        meta=meta or {},
    )
    db.add(entry)
    db.flush()
    return entry


def recent_activity(db: Session, tenant_id: int, limit: int = 15) -> list[AuditLog]:
    return list(
        db.scalars(
            select(AuditLog)
            .where(AuditLog.tenant_id == tenant_id)
            .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
            .limit(limit)
        )
    )
