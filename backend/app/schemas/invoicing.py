from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class ClientIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: str = ""
    phone: str = ""
    gstin: str = ""
    address: str = ""


class ClientOut(ClientIn):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime


class InvoiceItemIn(BaseModel):
    description: str = Field(min_length=1, max_length=255)
    quantity: Decimal = Field(gt=0, default=Decimal("1"))
    unit_price: Decimal = Field(ge=0)
    tax_rate: Decimal = Field(ge=0, le=100, default=Decimal("18"))


class InvoiceItemOut(InvoiceItemIn):
    model_config = ConfigDict(from_attributes=True)

    id: int
    line_total: Decimal


class InvoiceIn(BaseModel):
    client_id: int
    issue_date: date
    due_date: date
    notes: str = ""
    items: list[InvoiceItemIn] = Field(min_length=1)


class InvoiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    invoice_number: str
    client_id: int
    status: str
    issue_date: date
    due_date: date
    subtotal: Decimal
    tax_amount: Decimal
    total: Decimal
    amount_paid: Decimal
    currency: str
    notes: str
    items: list[InvoiceItemOut]


class PaymentIn(BaseModel):
    amount: Decimal = Field(gt=0)
    paid_at: date
    method: str = "bank_transfer"
    reference: str = ""


class ReceivablesSummary(BaseModel):
    total_outstanding: Decimal
    total_overdue: Decimal
    draft_count: int
    sent_count: int
    overdue_count: int
    paid_this_month: Decimal
    aging: dict[str, Decimal]  # "0-30", "31-60", "61-90", "90+"


class ReminderTemplate(BaseModel):
    subject: str
    body: str
