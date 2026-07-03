from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class HealthComponent(BaseModel):
    score: float  # 0-100 within the pillar
    weight: float
    detail: str


class HealthOut(BaseModel):
    score: float
    grade: str
    components: dict[str, HealthComponent]
    computed_at: datetime


class HealthHistoryPoint(BaseModel):
    score: float
    computed_at: datetime


class InsightOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    insight_type: str
    severity: str
    title: str
    explanation: str
    recommendation: str
    data: dict
    status: str
    created_at: datetime


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: str
    title: str
    body: str
    is_read: bool
    created_at: datetime


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int | None
    action: str
    entity_type: str
    entity_id: int | None
    meta: dict
    created_at: datetime


class SearchResult(BaseModel):
    entity_type: str  # transaction | invoice | client | loan | holding
    entity_id: int
    title: str
    subtitle: str
    url: str


class CashflowPoint(BaseModel):
    month: str  # YYYY-MM
    inflow: Decimal
    outflow: Decimal
    net: Decimal


class ForecastPoint(BaseModel):
    month: str
    projected_net: Decimal
    lower: Decimal
    upper: Decimal


class UpcomingItem(BaseModel):
    kind: str  # bill | emi | invoice_due
    label: str
    amount: Decimal
    due_date: date


class DashboardOut(BaseModel):
    """One payload that powers the executive workspace."""

    net_worth: Decimal
    net_worth_breakdown: dict[str, Decimal]
    health_score: float | None
    health_grade: str | None
    cashflow_last_6m: list[CashflowPoint]
    month_inflow: Decimal
    month_outflow: Decimal
    upcoming: list[UpcomingItem]
    receivables_outstanding: Decimal
    receivables_overdue: Decimal
    budget_alerts: int
    active_insights: int
    unread_notifications: int
    portfolio_value: Decimal
    total_debt: Decimal
    recent_activity: list[AuditLogOut]
