"""Cross-module endpoints: dashboard, health, insights, notifications,
search, audit."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, require_role
from app.models.platform import AuditLog
from app.models.tenancy import User
from app.schemas.platform import (
    AuditLogOut,
    DashboardOut,
    HealthHistoryPoint,
    HealthOut,
    InsightOut,
    NotificationOut,
    SearchResult,
)
from app.services import dashboard_service, health_service, insight_service, notification_service
from app.services.search_service import global_search

router = APIRouter(tags=["platform"])


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return dashboard_service.build_dashboard(db, user)


@router.get("/health-score", response_model=HealthOut)
def health_score(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    snapshot = health_service.latest(db, user.tenant_id)
    if snapshot is None:
        snapshot = health_service.compute_health(db, user.tenant_id)
        db.commit()
    return HealthOut(
        score=float(snapshot.score), grade=snapshot.grade,
        components=snapshot.components, computed_at=snapshot.computed_at,
    )


@router.post("/health-score/recompute", response_model=HealthOut)
def recompute_health(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    snapshot = health_service.compute_health(db, user.tenant_id)
    db.commit()
    return HealthOut(
        score=float(snapshot.score), grade=snapshot.grade,
        components=snapshot.components, computed_at=snapshot.computed_at,
    )


@router.get("/health-score/history", response_model=list[HealthHistoryPoint])
def health_history(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [
        HealthHistoryPoint(score=float(s.score), computed_at=s.computed_at)
        for s in health_service.history(db, user.tenant_id)
    ]


@router.get("/insights", response_model=list[InsightOut])
def insights(
    status: str = Query(default="active", pattern="^(active|dismissed|all)$"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return insight_service.list_insights(db, user.tenant_id, status)


@router.post("/insights/refresh", response_model=list[InsightOut])
def refresh_insights(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    insight_service.generate_insights(db, user.tenant_id)
    db.commit()
    return insight_service.list_insights(db, user.tenant_id, "active")


@router.post("/insights/{insight_id}/dismiss", response_model=InsightOut)
def dismiss_insight(insight_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return insight_service.dismiss_insight(db, user.tenant_id, insight_id)


@router.get("/notifications", response_model=list[NotificationOut])
def notifications(
    unread_only: bool = False,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return notification_service.list_notifications(db, user.tenant_id, unread_only)


@router.post("/notifications/read")
def mark_notifications_read(
    notification_id: int | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    count = notification_service.mark_read(db, user.tenant_id, notification_id)
    db.commit()
    return {"marked_read": count}


@router.get("/search", response_model=list[SearchResult])
def search(
    q: str = Query(min_length=2, max_length=80),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return global_search(db, user.tenant_id, q)


@router.get("/audit", response_model=list[AuditLogOut])
def audit_trail(
    limit: int = Query(default=50, le=200),
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    return list(
        db.scalars(
            select(AuditLog)
            .where(AuditLog.tenant_id == user.tenant_id)
            .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
            .limit(limit)
        )
    )
