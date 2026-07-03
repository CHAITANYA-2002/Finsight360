"""Tenant notifications, mostly created by event-bus subscribers."""

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.platform import Notification


def notify(
    db: Session,
    *,
    tenant_id: int,
    title: str,
    body: str = "",
    kind: str = "info",
    user_id: int | None = None,
) -> Notification:
    n = Notification(tenant_id=tenant_id, user_id=user_id, title=title, body=body, kind=kind)
    db.add(n)
    db.flush()
    return n


def list_notifications(db: Session, tenant_id: int, unread_only: bool = False, limit: int = 50) -> list[Notification]:
    q = select(Notification).where(Notification.tenant_id == tenant_id)
    if unread_only:
        q = q.where(Notification.is_read.is_(False))
    return list(db.scalars(q.order_by(Notification.created_at.desc(), Notification.id.desc()).limit(limit)))


def mark_read(db: Session, tenant_id: int, notification_id: int | None = None) -> int:
    q = update(Notification).where(Notification.tenant_id == tenant_id, Notification.is_read.is_(False))
    if notification_id is not None:
        q = q.where(Notification.id == notification_id)
    result = db.execute(q.values(is_read=True))
    return result.rowcount or 0


def unread_count(db: Session, tenant_id: int) -> int:
    from sqlalchemy import func

    return db.scalar(
        select(func.count()).select_from(Notification).where(
            Notification.tenant_id == tenant_id, Notification.is_read.is_(False)
        )
    ) or 0
