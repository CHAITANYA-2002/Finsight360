from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, require_role
from app.core.events import DomainEvent, bus
from app.models.lending import Loan
from app.models.tenancy import User
from app.schemas.lending import (
    AffordabilityRequest,
    AffordabilityResult,
    AmortizationRow,
    DebtOverview,
    LoanIn,
    LoanOut,
    RefinanceRequest,
    RefinanceResult,
)
from app.services import loan_service
from app.services.audit_service import write_audit

router = APIRouter(prefix="/loans", tags=["loans"])


def _get_loan(db: Session, tenant_id: int, loan_id: int) -> Loan:
    loan = db.scalar(select(Loan).where(Loan.tenant_id == tenant_id, Loan.id == loan_id))
    if loan is None:
        raise HTTPException(404, "Loan not found")
    return loan


@router.get("", response_model=list[LoanOut])
def list_loans(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    loans = db.scalars(
        select(Loan).where(Loan.tenant_id == user.tenant_id).order_by(Loan.created_at.desc())
    ).all()
    return [loan_service.loan_view(ln) for ln in loans]


@router.post("", response_model=LoanOut, status_code=201)
def create_loan(
    req: LoanIn,
    user: User = Depends(require_role("member")),
    db: Session = Depends(get_db),
):
    loan = Loan(tenant_id=user.tenant_id, **req.model_dump())
    db.add(loan)
    db.flush()
    write_audit(db, tenant_id=user.tenant_id, user_id=user.id, action="loan.created",
                entity_type="loan", entity_id=loan.id,
                meta={"name": loan.name, "principal": str(loan.principal)})
    bus.publish(db, DomainEvent(name="loan.created", tenant_id=user.tenant_id, user_id=user.id,
                                payload={"loan_id": loan.id}))
    db.commit()
    return loan_service.loan_view(loan)


@router.post("/{loan_id}/close", response_model=LoanOut)
def close_loan(
    loan_id: int,
    user: User = Depends(require_role("member")),
    db: Session = Depends(get_db),
):
    loan = _get_loan(db, user.tenant_id, loan_id)
    if loan.status == "closed":
        raise HTTPException(409, "Loan is already closed")
    loan.status = "closed"
    write_audit(db, tenant_id=user.tenant_id, user_id=user.id, action="loan.closed",
                entity_type="loan", entity_id=loan.id, meta={"name": loan.name})
    bus.publish(db, DomainEvent(name="loan.closed", tenant_id=user.tenant_id, user_id=user.id,
                                payload={"loan_id": loan.id}))
    db.commit()
    return loan_service.loan_view(loan)


@router.get("/overview", response_model=DebtOverview)
def overview(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return loan_service.debt_overview(db, user.tenant_id, Decimal(user.monthly_income or 0))


@router.get("/{loan_id}/schedule", response_model=list[AmortizationRow])
def schedule(loan_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    loan = _get_loan(db, user.tenant_id, loan_id)
    return loan_service.amortization_schedule(
        loan.principal, loan.annual_rate, loan.tenure_months, loan.start_date
    )


@router.post("/affordability", response_model=AffordabilityResult)
def affordability(
    req: AffordabilityRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return loan_service.affordability(
        db, user.tenant_id, req.monthly_income, req.principal, req.annual_rate, req.tenure_months
    )


@router.post("/refinance", response_model=RefinanceResult)
def refinance(
    req: RefinanceRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return loan_service.refinance_simulation(db, user.tenant_id, req)
