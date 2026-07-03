from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.lending import LOAN_TYPES


class LoanIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    loan_type: str = Field(default="personal", pattern=f"^({'|'.join(LOAN_TYPES)})$")
    lender: str = ""
    principal: Decimal = Field(gt=0)
    annual_rate: Decimal = Field(ge=0, le=60)
    tenure_months: int = Field(gt=0, le=480)
    start_date: date


class LoanOut(LoanIn):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: str
    emi: Decimal
    outstanding_principal: Decimal
    total_interest: Decimal
    months_elapsed: int
    months_remaining: int


class AmortizationRow(BaseModel):
    month: int
    payment_date: date
    emi: Decimal
    principal_component: Decimal
    interest_component: Decimal
    outstanding: Decimal


class AffordabilityRequest(BaseModel):
    monthly_income: Decimal = Field(gt=0)
    principal: Decimal = Field(gt=0)
    annual_rate: Decimal = Field(ge=0, le=60)
    tenure_months: int = Field(gt=0, le=480)


class AffordabilityResult(BaseModel):
    emi: Decimal
    foir: float  # fixed obligation to income ratio, incl. existing EMIs
    existing_emi_total: Decimal
    verdict: str  # comfortable | stretched | unaffordable
    explanation: str
    max_affordable_emi: Decimal


class RefinanceRequest(BaseModel):
    loan_id: int
    new_annual_rate: Decimal = Field(ge=0, le=60)
    new_tenure_months: int | None = Field(default=None, gt=0, le=480)
    processing_fee: Decimal = Field(default=Decimal("0"), ge=0)


class RefinanceResult(BaseModel):
    current_emi: Decimal
    new_emi: Decimal
    monthly_saving: Decimal
    total_interest_current: Decimal
    total_interest_new: Decimal
    net_saving_after_fee: Decimal
    break_even_months: int | None
    worthwhile: bool
    explanation: str


class DebtOverview(BaseModel):
    total_outstanding: Decimal
    total_emi_monthly: Decimal
    foir: float
    loan_count: int
    weighted_avg_rate: float
    debt_health: str  # healthy | manageable | stressed
