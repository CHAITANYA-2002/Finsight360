from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.expenses import CATEGORIES


class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    txn_date: date
    description: str
    merchant: str
    category: str
    category_source: str
    amount: Decimal
    txn_type: str
    account_name: str
    is_recurring: bool
    recurring_group: str | None


class TransactionUpdate(BaseModel):
    category: str = Field(pattern=f"^({'|'.join(CATEGORIES)})$")


class TransactionCreate(BaseModel):
    """Manual transaction entry — for users tracking on their own."""

    txn_date: date
    description: str = Field(min_length=1, max_length=280)
    amount: Decimal = Field(gt=0)
    txn_type: str = Field(pattern="^(debit|credit)$")
    category: str | None = Field(default=None, pattern=f"^({'|'.join(CATEGORIES)})$")
    merchant: str | None = Field(default=None, max_length=120)
    account_name: str = Field(default="primary", max_length=80)


class TransactionEdit(BaseModel):
    """Full edit of a transaction (any subset of fields)."""

    txn_date: date | None = None
    description: str | None = Field(default=None, min_length=1, max_length=280)
    amount: Decimal | None = Field(default=None, gt=0)
    txn_type: str | None = Field(default=None, pattern="^(debit|credit)$")
    category: str | None = Field(default=None, pattern=f"^({'|'.join(CATEGORIES)})$")
    merchant: str | None = Field(default=None, max_length=120)
    account_name: str | None = Field(default=None, max_length=80)


class ImportResult(BaseModel):
    batch_id: int
    bank_format: str
    row_count: int
    imported_count: int
    duplicate_count: int
    error_count: int


class BudgetIn(BaseModel):
    category: str = Field(pattern=f"^({'|'.join(CATEGORIES)})$")
    monthly_limit: Decimal = Field(gt=0)


class BudgetStatus(BaseModel):
    id: int
    category: str
    monthly_limit: Decimal
    spent: Decimal
    remaining: Decimal
    utilization_pct: float
    on_track: bool


class RecurringGroup(BaseModel):
    merchant: str
    category: str
    avg_amount: Decimal
    occurrences: int
    interval_days: float
    last_date: date
    is_subscription: bool


class BatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    bank_format: str
    row_count: int
    imported_count: int
    duplicate_count: int
    error_count: int
    created_at: datetime
