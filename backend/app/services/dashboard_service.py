"""Executive workspace payload — one endpoint, everything that matters."""

from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.invoicing import Invoice
from app.models.platform import Insight
from app.models.tenancy import User
from app.schemas.platform import DashboardOut, UpcomingItem
from app.services import (
    health_service,
    investment_service,
    loan_service,
    notification_service,
    recurring_service,
    transaction_service,
)
from app.services.audit_service import recent_activity
from app.services.invoice_service import receivables_summary

TWO_PLACES = Decimal("0.01")


def _upcoming_items(db: Session, tenant_id: int, today: date) -> list[UpcomingItem]:
    items: list[UpcomingItem] = []
    horizon = today + timedelta(days=30)

    # EMIs due next month (approximation: monthly on start-date day)
    for loan in loan_service.active_loans(db, tenant_id):
        emi = loan_service.compute_emi(loan.principal, loan.annual_rate, loan.tenure_months)
        day = min(loan.start_date.day, 28)
        next_due = date(today.year, today.month, day)
        if next_due < today:
            month_index = today.month % 12 + 1
            year = today.year + (today.month == 12)
            next_due = date(year, month_index, day)
        if next_due <= horizon:
            items.append(UpcomingItem(kind="emi", label=f"{loan.name} EMI", amount=emi, due_date=next_due))

    # recurring bills projected from their cadence
    for group in recurring_service.recurring_summary(db, tenant_id):
        projected = group.last_date + timedelta(days=round(group.interval_days))
        if today <= projected <= horizon:
            items.append(
                UpcomingItem(kind="bill", label=group.merchant, amount=group.avg_amount, due_date=projected)
            )

    # invoices we are owed, due within horizon
    due_invoices = db.scalars(
        select(Invoice).where(
            Invoice.tenant_id == tenant_id,
            Invoice.status.in_(("sent", "partially_paid")),
            Invoice.due_date <= horizon,
        )
    ).all()
    for inv in due_invoices:
        items.append(
            UpcomingItem(
                kind="invoice_due",
                label=f"Invoice {inv.invoice_number} due",
                amount=(Decimal(inv.total) - Decimal(inv.amount_paid)).quantize(TWO_PLACES),
                due_date=inv.due_date,
            )
        )

    items.sort(key=lambda i: i.due_date)
    return items[:10]


def build_dashboard(db: Session, user: User) -> DashboardOut:
    tenant_id = user.tenant_id
    today = date.today()

    cashflow = transaction_service.monthly_cashflow(db, tenant_id, months=6)
    month_key = f"{today.year:04d}-{today.month:02d}"
    this_month = next((p for p in cashflow if p.month == month_key), None)

    receivables = receivables_summary(db, tenant_id, today)
    portfolio_value = investment_service.current_value(
        investment_service.tenant_holdings(db, tenant_id)
    )
    income = Decimal(user.monthly_income or 0)
    debt = loan_service.debt_overview(db, tenant_id, income)

    # net worth: investments + receivables - debt (bank balances arrive via
    # future account linking; documented in ROADMAP)
    net_worth = (portfolio_value + receivables.total_outstanding - debt.total_outstanding).quantize(TWO_PLACES)

    health = health_service.latest(db, tenant_id)
    budgets = transaction_service.budget_statuses(db, tenant_id, today)
    active_insights = db.scalar(
        select(func.count()).select_from(Insight).where(
            Insight.tenant_id == tenant_id, Insight.status == "active"
        )
    ) or 0

    return DashboardOut(
        net_worth=net_worth,
        net_worth_breakdown={
            "investments": portfolio_value,
            "receivables": receivables.total_outstanding,
            "debt": -debt.total_outstanding,
        },
        health_score=float(health.score) if health else None,
        health_grade=health.grade if health else None,
        cashflow_last_6m=cashflow,
        month_inflow=this_month.inflow if this_month else Decimal("0.00"),
        month_outflow=this_month.outflow if this_month else Decimal("0.00"),
        upcoming=_upcoming_items(db, tenant_id, today),
        receivables_outstanding=receivables.total_outstanding,
        receivables_overdue=receivables.total_overdue,
        budget_alerts=sum(1 for b in budgets if not b.on_track),
        active_insights=active_insights,
        unread_notifications=notification_service.unread_count(db, tenant_id),
        portfolio_value=portfolio_value,
        total_debt=debt.total_outstanding,
        recent_activity=recent_activity(db, tenant_id, limit=10),
    )
