"""Loans. EMI, amortization, FOIR, and refinancing math live in
app.services.loan_service — the model stores facts, not derivations."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.tenancy import utcnow

LOAN_TYPES = ("home", "car", "personal", "education", "business", "gold", "other")


class Loan(Base):
    __tablename__ = "loans"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    loan_type: Mapped[str] = mapped_column(String(20), default="personal")
    lender: Mapped[str] = mapped_column(String(120), default="")
    principal: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    annual_rate: Mapped[Decimal] = mapped_column(Numeric(6, 3))  # percent, e.g. 8.500
    tenure_months: Mapped[int] = mapped_column()
    start_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(12), default="active")  # active | closed
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
