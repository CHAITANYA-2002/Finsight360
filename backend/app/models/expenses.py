"""Expense intelligence: imported transactions, import batches, budgets."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Index, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.tenancy import utcnow

# Canonical spend categories used across budgets, analytics, ML, and insights.
CATEGORIES = (
    "food_dining",
    "groceries",
    "transport",
    "fuel",
    "shopping",
    "entertainment",
    "utilities",
    "rent",
    "emi_payment",
    "insurance",
    "medical",
    "education",
    "travel",
    "subscriptions",
    "investments",
    "transfers",
    "salary",
    "business_income",
    "fees_charges",
    "cash_withdrawal",
    "other",
)


class ImportBatch(Base):
    __tablename__ = "import_batches"
    # The same file (by content hash) can only be imported once per tenant.
    __table_args__ = (UniqueConstraint("tenant_id", "content_hash", name="uq_import_tenant_hash"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    filename: Mapped[str] = mapped_column(String(255))
    bank_format: Mapped[str] = mapped_column(String(40))
    content_hash: Mapped[str] = mapped_column(String(64))
    row_count: Mapped[int] = mapped_column(default=0)
    imported_count: Mapped[int] = mapped_column(default=0)
    duplicate_count: Mapped[int] = mapped_column(default=0)
    error_count: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        # Row-level duplicate guard: same tenant + normalized content hash.
        UniqueConstraint("tenant_id", "row_hash", name="uq_txn_tenant_rowhash"),
        Index("ix_txn_tenant_date", "tenant_id", "txn_date"),
        Index("ix_txn_tenant_category", "tenant_id", "category"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    import_batch_id: Mapped[int | None] = mapped_column(ForeignKey("import_batches.id"), nullable=True)
    txn_date: Mapped[date] = mapped_column(Date)
    description: Mapped[str] = mapped_column(Text)
    merchant: Mapped[str] = mapped_column(String(120), default="")
    category: Mapped[str] = mapped_column(String(40), default="other")
    category_source: Mapped[str] = mapped_column(String(10), default="rule")  # rule | model | user
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))  # always positive
    txn_type: Mapped[str] = mapped_column(String(6))  # debit | credit
    account_name: Mapped[str] = mapped_column(String(80), default="primary")
    row_hash: Mapped[str] = mapped_column(String(64))
    is_recurring: Mapped[bool] = mapped_column(default=False)
    recurring_group: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Budget(Base):
    __tablename__ = "budgets"
    __table_args__ = (UniqueConstraint("tenant_id", "category", name="uq_budget_tenant_category"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    category: Mapped[str] = mapped_column(String(40))
    monthly_limit: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
