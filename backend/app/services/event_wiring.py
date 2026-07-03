"""Event graph wiring — the "connected business events" behavior.

    invoice.paid ─┐
    transactions.imported ─┤→ health recalculated → insights refreshed
    loan.created / closed ─┤       ↓
    holding.changed ───────┘   notification (for material events)
                                    ↓
                              audit entry (side-effect trail)

Publishers already write the primary audit entry; subscribers add the
derived-state trail so the audit log tells the whole story.
"""

import logging

from sqlalchemy.orm import Session

from app.core.events import DomainEvent, bus
from app.services import health_service, insight_service
from app.services.audit_service import write_audit
from app.services.notification_service import notify

logger = logging.getLogger("finsight.wiring")

# Events that change financial state and therefore invalidate the health score.
STATE_CHANGING_EVENTS = (
    "transactions.imported",
    "invoice.paid",
    "invoice.partially_paid",
    "invoice.sent",
    "loan.created",
    "loan.closed",
    "holding.changed",
    "budget.changed",
    "user.registered",
)


def _recalculate_health(db: Session, event: DomainEvent) -> None:
    snapshot = health_service.compute_health(db, event.tenant_id)
    write_audit(
        db, tenant_id=event.tenant_id, user_id=event.user_id,
        action="health.recalculated", entity_type="health_score", entity_id=snapshot.id,
        meta={"score": str(snapshot.score), "trigger": event.name},
    )


def _refresh_insights(db: Session, event: DomainEvent) -> None:
    created = insight_service.generate_insights(db, event.tenant_id)
    if created:
        write_audit(
            db, tenant_id=event.tenant_id, user_id=event.user_id,
            action="insights.generated", entity_type="insight", entity_id=None,
            meta={"new_insights": created, "trigger": event.name},
        )


def _notify_invoice_paid(db: Session, event: DomainEvent) -> None:
    notify(
        db, tenant_id=event.tenant_id, kind="invoice",
        title=f"Invoice {event.payload.get('number', '')} fully paid",
        body=f"₹{event.payload.get('amount', '')} received. Cashflow and financial health updated.",
    )


def _notify_import(db: Session, event: DomainEvent) -> None:
    notify(
        db, tenant_id=event.tenant_id, kind="import",
        title=f"{event.payload.get('imported', 0)} transactions imported",
        body="Categorization, recurring detection, and health score have been refreshed.",
    )


def wire_events() -> None:
    """Idempotent registration of all subscribers (called at startup)."""
    bus.clear()
    for name in STATE_CHANGING_EVENTS:
        bus.subscribe(name, _recalculate_health)
        bus.subscribe(name, _refresh_insights)
    # Goals don't feed the health score, but changing one can create or clear a
    # "behind on goal" insight, so refresh insights only.
    bus.subscribe("goal.changed", _refresh_insights)
    bus.subscribe("invoice.paid", _notify_invoice_paid)
    bus.subscribe("transactions.imported", _notify_import)
    logger.info("event bus wired: %d state-changing events", len(STATE_CHANGING_EVENTS))
