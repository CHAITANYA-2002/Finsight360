"""Loan mathematics: EMI, amortization, FOIR, affordability, refinancing.

All money math is Decimal. Reducing-balance EMI:
    EMI = P * r * (1+r)^n / ((1+r)^n - 1),  r = annual_rate / 12 / 100
"""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.lending import Loan
from app.schemas.lending import (
    AffordabilityResult,
    AmortizationRow,
    DebtOverview,
    RefinanceRequest,
    RefinanceResult,
)

TWO_PLACES = Decimal("0.01")

# FOIR thresholds used by lenders as rule of thumb (documented in docs/DESIGN notes)
FOIR_COMFORTABLE = 0.35
FOIR_STRETCHED = 0.50


def compute_emi(principal: Decimal, annual_rate: Decimal, tenure_months: int) -> Decimal:
    principal = Decimal(principal)
    if annual_rate == 0:
        return (principal / tenure_months).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    monthly_rate = Decimal(annual_rate) / Decimal("1200")
    factor = (Decimal("1") + monthly_rate) ** tenure_months
    emi = principal * monthly_rate * factor / (factor - Decimal("1"))
    return emi.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def amortization_schedule(
    principal: Decimal, annual_rate: Decimal, tenure_months: int, start: date
) -> list[AmortizationRow]:
    emi = compute_emi(principal, annual_rate, tenure_months)
    monthly_rate = Decimal(annual_rate) / Decimal("1200")
    outstanding = Decimal(principal)
    rows: list[AmortizationRow] = []
    for month in range(1, tenure_months + 1):
        interest = (outstanding * monthly_rate).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
        principal_component = emi - interest
        if month == tenure_months or principal_component >= outstanding:
            # final installment absorbs rounding drift
            principal_component = outstanding
            emi_this = (principal_component + interest).quantize(TWO_PLACES)
        else:
            emi_this = emi
        outstanding = (outstanding - principal_component).quantize(TWO_PLACES)
        month_index = start.month - 1 + month
        pay_date = date(start.year + month_index // 12, month_index % 12 + 1, min(start.day, 28))
        rows.append(
            AmortizationRow(
                month=month,
                payment_date=pay_date,
                emi=emi_this,
                principal_component=principal_component.quantize(TWO_PLACES),
                interest_component=interest,
                outstanding=outstanding,
            )
        )
        if outstanding <= 0:
            break
    return rows


def months_elapsed(loan: Loan, today: date | None = None) -> int:
    today = today or date.today()
    elapsed = (today.year - loan.start_date.year) * 12 + (today.month - loan.start_date.month)
    return max(0, min(elapsed, loan.tenure_months))


def outstanding_principal(loan: Loan, today: date | None = None) -> Decimal:
    elapsed = months_elapsed(loan, today)
    if elapsed == 0:
        return Decimal(loan.principal).quantize(TWO_PLACES)
    if elapsed >= loan.tenure_months or loan.status == "closed":
        return Decimal("0.00")
    schedule = amortization_schedule(loan.principal, loan.annual_rate, loan.tenure_months, loan.start_date)
    return schedule[elapsed - 1].outstanding


def total_interest(principal: Decimal, annual_rate: Decimal, tenure_months: int) -> Decimal:
    emi = compute_emi(principal, annual_rate, tenure_months)
    return (emi * tenure_months - Decimal(principal)).quantize(TWO_PLACES)


def loan_view(loan: Loan, today: date | None = None) -> dict:
    elapsed = months_elapsed(loan, today)
    return {
        "id": loan.id,
        "name": loan.name,
        "loan_type": loan.loan_type,
        "lender": loan.lender,
        "principal": Decimal(loan.principal),
        "annual_rate": Decimal(loan.annual_rate),
        "tenure_months": loan.tenure_months,
        "start_date": loan.start_date,
        "status": loan.status,
        "emi": compute_emi(loan.principal, loan.annual_rate, loan.tenure_months),
        "outstanding_principal": outstanding_principal(loan, today),
        "total_interest": total_interest(loan.principal, loan.annual_rate, loan.tenure_months),
        "months_elapsed": elapsed,
        "months_remaining": max(0, loan.tenure_months - elapsed),
    }


def active_loans(db: Session, tenant_id: int) -> list[Loan]:
    return list(db.scalars(select(Loan).where(Loan.tenant_id == tenant_id, Loan.status == "active")))


def total_monthly_emi(db: Session, tenant_id: int) -> Decimal:
    total = sum(
        (compute_emi(ln.principal, ln.annual_rate, ln.tenure_months) for ln in active_loans(db, tenant_id)),
        Decimal("0"),
    )
    return total.quantize(TWO_PLACES)


def affordability(
    db: Session, tenant_id: int, monthly_income: Decimal,
    principal: Decimal, annual_rate: Decimal, tenure_months: int,
) -> AffordabilityResult:
    new_emi = compute_emi(principal, annual_rate, tenure_months)
    existing = total_monthly_emi(db, tenant_id)
    income = Decimal(monthly_income)
    foir = float((existing + new_emi) / income) if income > 0 else 1.0

    if foir <= FOIR_COMFORTABLE:
        verdict = "comfortable"
        explanation = (
            f"Total EMIs of ₹{existing + new_emi:,.2f} would be {foir:.0%} of your monthly income — "
            f"within the {FOIR_COMFORTABLE:.0%} comfort threshold lenders prefer."
        )
    elif foir <= FOIR_STRETCHED:
        verdict = "stretched"
        explanation = (
            f"Total EMIs would consume {foir:.0%} of income. Between {FOIR_COMFORTABLE:.0%} and "
            f"{FOIR_STRETCHED:.0%} is fundable but leaves little room for savings or shocks."
        )
    else:
        verdict = "unaffordable"
        explanation = (
            f"Total EMIs would consume {foir:.0%} of income — beyond the {FOIR_STRETCHED:.0%} FOIR "
            "ceiling most lenders apply. Consider a longer tenure or lower principal."
        )
    max_affordable = (income * Decimal(str(FOIR_STRETCHED)) - existing).quantize(TWO_PLACES)
    return AffordabilityResult(
        emi=new_emi,
        foir=round(foir, 4),
        existing_emi_total=existing,
        verdict=verdict,
        explanation=explanation,
        max_affordable_emi=max(max_affordable, Decimal("0")),
    )


def refinance_simulation(db: Session, tenant_id: int, req: RefinanceRequest) -> RefinanceResult:
    loan = db.scalar(select(Loan).where(Loan.tenant_id == tenant_id, Loan.id == req.loan_id))
    if loan is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Loan not found")
    remaining = max(1, loan.tenure_months - months_elapsed(loan))
    outstanding = outstanding_principal(loan)
    if outstanding <= 0:
        raise HTTPException(status.HTTP_409_CONFLICT, "Loan has no outstanding balance to refinance")

    new_tenure = req.new_tenure_months or remaining
    current_emi = compute_emi(loan.principal, loan.annual_rate, loan.tenure_months)
    new_emi = compute_emi(outstanding, req.new_annual_rate, new_tenure)

    interest_current = (current_emi * remaining - outstanding).quantize(TWO_PLACES)
    interest_new = (new_emi * new_tenure - outstanding).quantize(TWO_PLACES)
    net_saving = (interest_current - interest_new - Decimal(req.processing_fee)).quantize(TWO_PLACES)
    monthly_saving = (current_emi - new_emi).quantize(TWO_PLACES)

    break_even = None
    if monthly_saving > 0 and req.processing_fee > 0:
        break_even = int((Decimal(req.processing_fee) / monthly_saving).to_integral_value(ROUND_HALF_UP)) + 1
    worthwhile = net_saving > 0

    explanation = (
        f"Refinancing ₹{outstanding:,.2f} at {req.new_annual_rate}% over {new_tenure} months changes the EMI "
        f"from ₹{current_emi:,.2f} to ₹{new_emi:,.2f}. Remaining interest falls from ₹{interest_current:,.2f} "
        f"to ₹{interest_new:,.2f}; after the ₹{req.processing_fee:,.2f} fee the net "
        f"{'saving is' if worthwhile else 'position is a loss of'} ₹{abs(net_saving):,.2f}."
    )
    return RefinanceResult(
        current_emi=current_emi,
        new_emi=new_emi,
        monthly_saving=monthly_saving,
        total_interest_current=interest_current,
        total_interest_new=interest_new,
        net_saving_after_fee=net_saving,
        break_even_months=break_even,
        worthwhile=worthwhile,
        explanation=explanation,
    )


def debt_overview(db: Session, tenant_id: int, monthly_income: Decimal) -> DebtOverview:
    loans = active_loans(db, tenant_id)
    outstanding_total = sum((outstanding_principal(ln) for ln in loans), Decimal("0"))
    emi_total = total_monthly_emi(db, tenant_id)
    income = Decimal(monthly_income)
    foir = float(emi_total / income) if income > 0 else (1.0 if emi_total > 0 else 0.0)

    if outstanding_total > 0:
        weighted_rate = float(
            sum(outstanding_principal(ln) * Decimal(ln.annual_rate) for ln in loans) / outstanding_total
        )
    else:
        weighted_rate = 0.0

    health = "healthy" if foir <= FOIR_COMFORTABLE else "manageable" if foir <= FOIR_STRETCHED else "stressed"
    return DebtOverview(
        total_outstanding=outstanding_total.quantize(TWO_PLACES),
        total_emi_monthly=emi_total,
        foir=round(foir, 4),
        loan_count=len(loans),
        weighted_avg_rate=round(weighted_rate, 2),
        debt_health=health,
    )
