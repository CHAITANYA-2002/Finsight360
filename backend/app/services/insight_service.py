"""AI Insight Engine.

Not a chatbot: a battery of analyzers that run on domain events and emit
actionable, explained insights. Each analyzer returns candidate insights
with a dedupe_key; existing active insights with the same key are updated
rather than duplicated, so the feed stays clean across re-runs.
"""

import logging
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.invoicing import Invoice
from app.models.platform import Insight
from app.models.tenancy import User
from app.services import (
    investment_service,
    loan_service,
    recurring_service,
    transaction_service,
)

logger = logging.getLogger("finsight.insights")


def _candidate(insight_type: str, severity: str, title: str, explanation: str,
               recommendation: str, dedupe_key: str, data: dict | None = None) -> dict:
    return {
        "insight_type": insight_type, "severity": severity, "title": title,
        "explanation": explanation, "recommendation": recommendation,
        "dedupe_key": dedupe_key[:160], "data": data or {},
    }


def _tenant_income(db: Session, tenant_id: int) -> Decimal:
    return Decimal(
        db.scalar(select(User.monthly_income).where(User.tenant_id == tenant_id, User.role == "owner")) or 0
    )


# --- analyzers -------------------------------------------------------------

def _spending_anomalies(db: Session, tenant_id: int) -> list[dict]:
    out = []
    for a in transaction_service.detect_anomalies(db, tenant_id)[:5]:
        out.append(_candidate(
            "spending_anomaly", "warning",
            f"Unusual {a['category'].replace('_', ' ')} spend: ₹{a['amount']:,.0f} at {a['merchant']}",
            f"On {a['date']} you spent ₹{a['amount']:,.0f} at {a['merchant']} — your typical "
            f"{a['category'].replace('_', ' ')} transaction is ₹{a['typical_amount']:,.0f} "
            f"(robust z-score {a['z_score']}).",
            "Verify this transaction. If it's legitimate but exceptional, no action needed; "
            "if unexpected, check for billing errors or fraud.",
            f"anomaly:{a['transaction_id']}",
            data=a,
        ))
    return out


def _cashflow_risks(db: Session, tenant_id: int) -> list[dict]:
    out = []
    forecast = transaction_service.forecast_cashflow(db, tenant_id, horizon=3)
    for point in forecast:
        if point.projected_net < 0:
            out.append(_candidate(
                "liquidity_shortage", "critical" if point.upper < 0 else "warning",
                f"Projected cash shortfall in {point.month}",
                f"The cashflow model projects a net outflow of ₹{-point.projected_net:,.0f} in "
                f"{point.month} (80% band: ₹{-point.upper:,.0f} to ₹{-point.lower:,.0f}), based on "
                "Holt exponential smoothing over your monthly history.",
                "Line up receivables collection or defer discretionary spends before that month; "
                "keep at least one month of expenses liquid.",
                f"liquidity:{point.month}",
                data={"month": point.month, "projected_net": str(point.projected_net)},
            ))
            break  # nearest shortfall only
    return out


def _debt_warnings(db: Session, tenant_id: int) -> list[dict]:
    income = _tenant_income(db, tenant_id)
    debt = loan_service.debt_overview(db, tenant_id, income)
    out = []
    if debt.foir > loan_service.FOIR_STRETCHED:
        out.append(_candidate(
            "debt_warning", "critical",
            f"EMIs consume {debt.foir:.0%} of income",
            f"Your {debt.loan_count} active loans require ₹{debt.total_emi_monthly:,.0f}/month, "
            f"which is {debt.foir:.0%} of stated income — above the {loan_service.FOIR_STRETCHED:.0%} "
            "FOIR ceiling lenders consider safe.",
            "Prioritize prepaying the highest-rate loan, or explore refinancing via the Loan Center's "
            "simulator to reduce the monthly burden.",
            "debt:foir_high",
            data={"foir": debt.foir},
        ))
    elif debt.foir > loan_service.FOIR_COMFORTABLE:
        out.append(_candidate(
            "debt_warning", "warning",
            f"Debt load is elevated ({debt.foir:.0%} FOIR)",
            f"EMIs of ₹{debt.total_emi_monthly:,.0f}/month take {debt.foir:.0%} of income — "
            f"manageable, but above the {loan_service.FOIR_COMFORTABLE:.0%} comfort level.",
            "Avoid new debt until an existing loan closes, and route any bonus toward prepayment.",
            "debt:foir_elevated",
            data={"foir": debt.foir},
        ))
    return out


def _subscription_waste(db: Session, tenant_id: int) -> list[dict]:
    groups = recurring_service.recurring_summary(db, tenant_id)
    subs = [g for g in groups if g.is_subscription]
    out = []
    total = sum((g.avg_amount * Decimal("30") / Decimal(str(max(g.interval_days, 1))) for g in subs), Decimal("0"))
    income = _tenant_income(db, tenant_id)
    if income > 0 and total / income > Decimal("0.10"):
        names = ", ".join(g.merchant for g in subs[:5])
        out.append(_candidate(
            "subscription_waste", "warning",
            f"Recurring commitments run ₹{total:,.0f}/month",
            f"Detected {len(subs)} recurring payments ({names}…) totalling ₹{total:,.0f}/month — "
            f"{float(total / income):.0%} of income.",
            "Review the recurring list in Expense Intelligence and cancel anything unused; "
            "even one dropped subscription compounds over a year.",
            "subscriptions:load_high",
            data={"monthly_total": str(total), "count": len(subs)},
        ))
    return out


def _collection_risks(db: Session, tenant_id: int) -> list[dict]:
    today = date.today()
    overdue = db.scalars(
        select(Invoice).where(Invoice.tenant_id == tenant_id, Invoice.status == "overdue")
    ).all()
    out = []
    for inv in overdue:
        days = (today - inv.due_date).days
        balance = Decimal(inv.total) - Decimal(inv.amount_paid)
        if days >= 15:
            out.append(_candidate(
                "collection_risk", "critical" if days > 45 else "warning",
                f"Invoice {inv.invoice_number} is {days} days overdue",
                f"₹{balance:,.0f} from client #{inv.client_id} has been outstanding since "
                f"{inv.due_date:%d %b %Y}. Collection probability drops sharply after 60 days.",
                "Send a firm reminder from the invoice page and consider a follow-up call. "
                "For repeat late-payers, require partial advance on future work.",
                f"collection:{inv.id}:{days // 15}",
                data={"invoice_id": inv.id, "days_overdue": days, "balance": str(balance)},
            ))
    return out[:5]


def _investment_insights(db: Session, tenant_id: int) -> list[dict]:
    out = []
    ov = investment_service.overview(db, tenant_id)
    if ov.concentration_flag:
        out.append(_candidate(
            "investment_concentration", "warning",
            "Portfolio concentration risk",
            f"{ov.concentration_flag}. A single-position drawdown would disproportionately "
            "hit your net worth.",
            "Trim the oversized position gradually and redeploy into underweight asset classes "
            "(see rebalancing suggestions).",
            "concentration:holding",
            data={"flag": ov.concentration_flag},
        ))
    actionable = [s for s in investment_service.rebalance_suggestions(db, tenant_id) if s.action != "hold"]
    if len(actionable) >= 2 and ov.current_value > 0:
        worst = actionable[0]
        out.append(_candidate(
            "rebalancing", "info",
            "Portfolio has drifted from target allocation",
            f"{len(actionable)} asset classes are outside the 5% band; the largest drift is "
            f"{worst.asset_class} at {worst.current_pct:.1f}% vs a {worst.target_pct:.0f}% target.",
            "Open Investment Center → Rebalancing for the full trade list.",
            "rebalance:drift",
        ))
    return out


def _budget_recommendations(db: Session, tenant_id: int) -> list[dict]:
    out = []
    statuses = transaction_service.budget_statuses(db, tenant_id)
    for b in statuses:
        if b.utilization_pct >= 100:
            out.append(_candidate(
                "budget_recommendation", "warning",
                f"{b.category.replace('_', ' ').title()} budget exceeded",
                f"You've spent ₹{b.spent:,.0f} against a ₹{b.monthly_limit:,.0f} monthly limit "
                f"({b.utilization_pct:.0f}%).",
                "Freeze discretionary spend in this category for the rest of the month, or raise "
                "the limit if it is consistently unrealistic.",
                f"budget:over:{b.category}:{date.today():%Y-%m}",
                data={"category": b.category, "utilization": b.utilization_pct},
            ))
    # suggest budgets for heavy uncapped categories
    if not statuses:
        spend = transaction_service.spending_by_category(db, tenant_id)
        top = sorted(spend.items(), key=lambda kv: kv[1], reverse=True)[:1]
        if top and top[0][1] > 0:
            category, amount = top[0]
            out.append(_candidate(
                "budget_recommendation", "info",
                "Set your first budget",
                f"Your largest spend category is {category.replace('_', ' ')} (₹{amount:,.0f} total). "
                "Budgets turn raw history into a controllable plan.",
                f"Create a monthly budget for {category.replace('_', ' ')} in Expense Intelligence.",
                "budget:first",
            ))
    return out[:4]


def _savings_goals(db: Session, tenant_id: int) -> list[dict]:
    from app.services import goal_service

    out = []
    for goal in goal_service.list_goals(db, tenant_id):
        if goal.status == "achieved":
            continue
        if not goal.on_track and goal.target_date:
            out.append(_candidate(
                "savings_goal", "warning",
                f"Behind on '{goal.name}' goal",
                f"You've saved ₹{goal.saved_amount:,.0f} of ₹{goal.target_amount:,.0f} "
                f"({goal.progress_pct:.0f}%). {goal.pace_note}",
                f"Set up an automatic transfer of about ₹{goal.monthly_needed:,.0f}/month to get back on pace."
                if goal.monthly_needed else "Add a contribution to move this goal forward.",
                f"goal:behind:{goal.id}",
                data={"goal_id": goal.id, "progress": goal.progress_pct},
            ))
    return out[:3]


ANALYZERS = (
    _spending_anomalies,
    _cashflow_risks,
    _debt_warnings,
    _subscription_waste,
    _collection_risks,
    _investment_insights,
    _budget_recommendations,
    _savings_goals,
)


def generate_insights(db: Session, tenant_id: int) -> int:
    """Run all analyzers; upsert by dedupe_key. Returns count of new insights."""
    existing = {
        i.dedupe_key: i
        for i in db.scalars(
            select(Insight).where(Insight.tenant_id == tenant_id, Insight.status == "active")
        )
    }
    created = 0
    for analyzer in ANALYZERS:
        try:
            for c in analyzer(db, tenant_id):
                if c["dedupe_key"] in existing:
                    current = existing[c["dedupe_key"]]
                    current.severity = c["severity"]
                    current.explanation = c["explanation"]
                    current.data = c["data"]
                else:
                    db.add(Insight(tenant_id=tenant_id, **c))
                    created += 1
        except Exception:  # noqa: BLE001 — one analyzer must not kill the batch
            logger.exception("insight analyzer %s failed", analyzer.__name__)
    db.flush()
    return created


def list_insights(db: Session, tenant_id: int, status_filter: str = "active") -> list[Insight]:
    q = select(Insight).where(Insight.tenant_id == tenant_id)
    if status_filter != "all":
        q = q.where(Insight.status == status_filter)
    severity_rank = {"critical": 0, "warning": 1, "info": 2}
    rows = list(db.scalars(q.order_by(Insight.created_at.desc())))
    rows.sort(key=lambda i: severity_rank.get(i.severity, 3))
    return rows


def dismiss_insight(db: Session, tenant_id: int, insight_id: int) -> Insight:
    from fastapi import HTTPException, status as http_status

    insight = db.scalar(select(Insight).where(Insight.tenant_id == tenant_id, Insight.id == insight_id))
    if insight is None:
        raise HTTPException(http_status.HTTP_404_NOT_FOUND, "Insight not found")
    insight.status = "dismissed"
    db.commit()
    return insight
