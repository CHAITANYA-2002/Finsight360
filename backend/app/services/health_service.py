"""Financial Health Engine.

One 0–100 score from eight weighted pillars. Every pillar returns
(score 0–100, human-readable detail) so the total is fully explainable.
Recalculated by event subscribers whenever any module changes state; each
computation is persisted as a HealthScore snapshot for trend history.

Weights (sum = 1.0) reflect impact on financial resilience:
    savings_rate          0.20   cashflow_stability    0.15
    debt_burden           0.15   budget_adherence      0.10
    emergency_fund        0.15   investment_diversif.  0.10
    recurring_load        0.05   payment_behaviour     0.10
"""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.invoicing import Invoice
from app.models.platform import HealthScore
from app.models.tenancy import User
from app.services import investment_service, loan_service, recurring_service, transaction_service

WEIGHTS = {
    "savings_rate": 0.20,
    "cashflow_stability": 0.15,
    "debt_burden": 0.15,
    "budget_adherence": 0.10,
    "emergency_fund": 0.15,
    "investment_diversification": 0.10,
    "recurring_load": 0.05,
    "payment_behaviour": 0.10,
}


def _grade(score: float) -> str:
    if score >= 85:
        return "A+"
    if score >= 75:
        return "A"
    if score >= 65:
        return "B+"
    if score >= 55:
        return "B"
    if score >= 45:
        return "C"
    return "D"


def _clamp(value: float) -> float:
    return max(0.0, min(100.0, value))


def _tenant_monthly_income(db: Session, tenant_id: int) -> Decimal:
    total = db.scalar(
        select(User.monthly_income).where(User.tenant_id == tenant_id, User.role == "owner")
    )
    return Decimal(total or 0)


def compute_health(db: Session, tenant_id: int, persist: bool = True) -> HealthScore:
    cashflow = transaction_service.monthly_cashflow(db, tenant_id, months=6)
    income = _tenant_monthly_income(db, tenant_id)
    components: dict[str, dict] = {}

    # 1. savings rate: average (inflow - outflow) / inflow over 6 months
    if cashflow and any(p.inflow > 0 for p in cashflow):
        inflow = sum(float(p.inflow) for p in cashflow)
        net = sum(float(p.net) for p in cashflow)
        rate = net / inflow if inflow else 0.0
        score = _clamp(rate / 0.30 * 100)  # 30%+ savings rate = full marks
        detail = f"Saving {rate:.0%} of inflows over the last {len(cashflow)} months (target 30%)."
    else:
        score, detail = 50.0, "No transaction history yet — neutral score."
    components["savings_rate"] = {"score": round(score, 1), "detail": detail}

    # 2. cashflow stability: months with positive net / months observed
    if cashflow:
        positive = sum(1 for p in cashflow if p.net > 0)
        score = _clamp(positive / len(cashflow) * 100)
        detail = f"{positive} of the last {len(cashflow)} months were cashflow-positive."
    else:
        score, detail = 50.0, "No cashflow history yet — neutral score."
    components["cashflow_stability"] = {"score": round(score, 1), "detail": detail}

    # 3. debt burden: FOIR mapped to score (0% FOIR=100, 50%+=0)
    debt = loan_service.debt_overview(db, tenant_id, income)
    score = _clamp((1 - debt.foir / loan_service.FOIR_STRETCHED) * 100)
    detail = f"EMIs consume {debt.foir:.0%} of monthly income across {debt.loan_count} active loans."
    components["debt_burden"] = {"score": round(score, 1), "detail": detail}

    # 4. budget adherence: share of budgets on track
    budgets = transaction_service.budget_statuses(db, tenant_id)
    if budgets:
        on_track = sum(1 for b in budgets if b.on_track)
        score = _clamp(on_track / len(budgets) * 100)
        detail = f"{on_track} of {len(budgets)} budgets are on track this month."
    else:
        score, detail = 60.0, "No budgets configured — set budgets to strengthen this pillar."
    components["budget_adherence"] = {"score": round(score, 1), "detail": detail}

    # 5. emergency fund: liquid months = avg positive net worth proxy / monthly outflow
    monthly_outflow = (
        sum(float(p.outflow) for p in cashflow) / len(cashflow) if cashflow else 0.0
    )
    cash_like = float(
        sum(
            (Decimal(h.quantity) * Decimal(h.current_price)
             for h in investment_service.tenant_holdings(db, tenant_id)
             if h.asset_class in ("cash", "debt")),
            Decimal("0"),
        )
    )
    if monthly_outflow > 0:
        months_covered = cash_like / monthly_outflow
        score = _clamp(months_covered / 6 * 100)  # 6 months = full marks
        detail = f"Liquid assets cover {months_covered:.1f} months of spending (target 6)."
    else:
        score, detail = 50.0, "Not enough spending history to size an emergency fund."
    components["emergency_fund"] = {"score": round(score, 1), "detail": detail}

    # 6. investment diversification
    holdings = investment_service.tenant_holdings(db, tenant_id)
    if holdings:
        score = investment_service.diversification_score(holdings)
        detail = f"Diversification across {len(holdings)} holdings and {len({h.asset_class for h in holdings})} asset classes."
    else:
        score, detail = 40.0, "No investments tracked yet."
    components["investment_diversification"] = {"score": round(score, 1), "detail": detail}

    # 7. recurring load: committed recurring outflow vs income
    recurring = float(recurring_service.monthly_recurring_load(db, tenant_id))
    if income > 0:
        share = recurring / float(income)
        score = _clamp((1 - share / 0.5) * 100)  # 50%+ committed = 0
        detail = f"₹{recurring:,.0f}/month is committed to recurring payments ({share:.0%} of income)."
    else:
        score, detail = 50.0, "Monthly income not set — add it in your profile."
    components["recurring_load"] = {"score": round(score, 1), "detail": detail}

    # 8. payment behaviour: overdue receivables handling + invoice discipline
    invoices = db.scalars(select(Invoice).where(Invoice.tenant_id == tenant_id)).all()
    settled = [i for i in invoices if i.status == "paid"]
    overdue = [i for i in invoices if i.status == "overdue"]
    if invoices:
        overdue_ratio = len(overdue) / len(invoices)
        score = _clamp((1 - overdue_ratio * 2) * 100)
        detail = f"{len(overdue)} of {len(invoices)} invoices are overdue; {len(settled)} settled."
    else:
        score, detail = 70.0, "No invoices yet — neutral-positive score."
    components["payment_behaviour"] = {"score": round(score, 1), "detail": detail}

    total = sum(components[k]["score"] * w for k, w in WEIGHTS.items())
    for key, weight in WEIGHTS.items():
        components[key]["weight"] = weight

    snapshot = HealthScore(
        tenant_id=tenant_id,
        score=Decimal(str(round(total, 2))),
        grade=_grade(total),
        components=components,
    )
    if persist:
        db.add(snapshot)
        db.flush()
    return snapshot


def latest(db: Session, tenant_id: int) -> HealthScore | None:
    return db.scalar(
        select(HealthScore)
        .where(HealthScore.tenant_id == tenant_id)
        .order_by(HealthScore.computed_at.desc(), HealthScore.id.desc())
        .limit(1)
    )


def history(db: Session, tenant_id: int, limit: int = 30) -> list[HealthScore]:
    rows = db.scalars(
        select(HealthScore)
        .where(HealthScore.tenant_id == tenant_id)
        .order_by(HealthScore.computed_at.desc(), HealthScore.id.desc())
        .limit(limit)
    ).all()
    return list(reversed(rows))
