"""Invoice lifecycle, payments, and receivables analytics.

Business rules enforced here (see docs/ARCHITECTURE.md#business-rules):
- invoice numbers are sequential per tenant (INV-YYYY-NNNN) and unique;
- only draft invoices are editable; paid/cancelled invoices are immutable;
- state transitions follow INVOICE_TRANSITIONS; money received blocks cancel;
- overpayment is rejected; payments drive sent -> partially_paid -> paid;
- every mutation writes an audit entry; payment publishes invoice.paid.
"""

from datetime import date
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.events import DomainEvent, bus
from app.models.invoicing import INVOICE_TRANSITIONS, Client, Invoice, InvoiceItem, InvoicePayment
from app.models.tenancy import User
from app.schemas.invoicing import InvoiceIn, PaymentIn, ReceivablesSummary, ReminderTemplate
from app.services.audit_service import write_audit

TWO_PLACES = Decimal("0.01")


def _base_status(invoice: Invoice) -> str:
    # "overdue" is a stored view-state; transitions validate against the
    # underlying money state.
    if invoice.status != "overdue":
        return invoice.status
    return "partially_paid" if Decimal(invoice.amount_paid) > 0 else "sent"


def _assert_transition(invoice: Invoice, target: str) -> None:
    current = _base_status(invoice)
    if target not in INVOICE_TRANSITIONS[current]:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"Cannot move invoice from '{invoice.status}' to '{target}'"
        )


def next_invoice_number(db: Session, tenant_id: int, year: int) -> str:
    prefix = f"INV-{year}-"
    last = db.scalar(
        select(func.max(Invoice.invoice_number)).where(
            Invoice.tenant_id == tenant_id, Invoice.invoice_number.like(f"{prefix}%")
        )
    )
    seq = int(last.rsplit("-", 1)[1]) + 1 if last else 1
    return f"{prefix}{seq:04d}"


def _compute_totals(invoice: Invoice, items: list[InvoiceItem]) -> None:
    subtotal = sum((Decimal(i.line_total) for i in items), Decimal("0"))
    tax = sum(
        (Decimal(i.line_total) * Decimal(i.tax_rate) / Decimal("100") for i in items), Decimal("0")
    )
    invoice.subtotal = subtotal.quantize(TWO_PLACES)
    invoice.tax_amount = tax.quantize(TWO_PLACES)
    invoice.total = (subtotal + tax).quantize(TWO_PLACES)


def _build_items(data: InvoiceIn) -> list[InvoiceItem]:
    items = []
    for item in data.items:
        line_total = (Decimal(item.quantity) * Decimal(item.unit_price)).quantize(TWO_PLACES)
        items.append(
            InvoiceItem(
                description=item.description,
                quantity=item.quantity,
                unit_price=item.unit_price,
                tax_rate=item.tax_rate,
                line_total=line_total,
            )
        )
    return items


def get_invoice(db: Session, tenant_id: int, invoice_id: int) -> Invoice:
    invoice = db.scalar(
        select(Invoice)
        .options(selectinload(Invoice.items), selectinload(Invoice.client))
        .where(Invoice.tenant_id == tenant_id, Invoice.id == invoice_id)
    )
    if invoice is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Invoice not found")
    return invoice


def create_invoice(db: Session, user: User, data: InvoiceIn) -> Invoice:
    client = db.scalar(
        select(Client).where(Client.tenant_id == user.tenant_id, Client.id == data.client_id)
    )
    if client is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Client not found")
    if data.due_date < data.issue_date:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Due date cannot precede issue date")

    invoice = Invoice(
        tenant_id=user.tenant_id,
        client_id=client.id,
        invoice_number=next_invoice_number(db, user.tenant_id, data.issue_date.year),
        issue_date=data.issue_date,
        due_date=data.due_date,
        notes=data.notes,
        items=_build_items(data),
    )
    _compute_totals(invoice, invoice.items)
    db.add(invoice)
    db.flush()
    write_audit(db, tenant_id=user.tenant_id, user_id=user.id, action="invoice.created",
                entity_type="invoice", entity_id=invoice.id,
                meta={"number": invoice.invoice_number, "total": str(invoice.total)})
    db.commit()
    return get_invoice(db, user.tenant_id, invoice.id)


def update_invoice(db: Session, user: User, invoice_id: int, data: InvoiceIn) -> Invoice:
    invoice = get_invoice(db, user.tenant_id, invoice_id)
    if invoice.status != "draft":
        raise HTTPException(status.HTTP_409_CONFLICT, "Only draft invoices can be edited")
    if data.due_date < data.issue_date:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Due date cannot precede issue date")
    invoice.client_id = data.client_id
    invoice.issue_date = data.issue_date
    invoice.due_date = data.due_date
    invoice.notes = data.notes
    invoice.items.clear()
    invoice.items.extend(_build_items(data))
    _compute_totals(invoice, invoice.items)
    write_audit(db, tenant_id=user.tenant_id, user_id=user.id, action="invoice.updated",
                entity_type="invoice", entity_id=invoice.id, meta={"total": str(invoice.total)})
    db.commit()
    return get_invoice(db, user.tenant_id, invoice.id)


def send_invoice(db: Session, user: User, invoice_id: int) -> Invoice:
    invoice = get_invoice(db, user.tenant_id, invoice_id)
    _assert_transition(invoice, "sent")
    invoice.status = "sent"
    write_audit(db, tenant_id=user.tenant_id, user_id=user.id, action="invoice.sent",
                entity_type="invoice", entity_id=invoice.id, meta={"number": invoice.invoice_number})
    bus.publish(db, DomainEvent(name="invoice.sent", tenant_id=user.tenant_id, user_id=user.id,
                                payload={"invoice_id": invoice.id, "total": str(invoice.total)}))
    db.commit()
    return invoice


def cancel_invoice(db: Session, user: User, invoice_id: int) -> Invoice:
    invoice = get_invoice(db, user.tenant_id, invoice_id)
    if Decimal(invoice.amount_paid) > 0:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cannot cancel an invoice that has received payment")
    _assert_transition(invoice, "cancelled")
    invoice.status = "cancelled"
    write_audit(db, tenant_id=user.tenant_id, user_id=user.id, action="invoice.cancelled",
                entity_type="invoice", entity_id=invoice.id, meta={"number": invoice.invoice_number})
    db.commit()
    return invoice


def record_payment(db: Session, user: User, invoice_id: int, data: PaymentIn) -> Invoice:
    invoice = get_invoice(db, user.tenant_id, invoice_id)
    if _base_status(invoice) not in {"sent", "partially_paid"}:
        raise HTTPException(status.HTTP_409_CONFLICT,
                            f"Cannot record payment on a '{invoice.status}' invoice")
    balance = Decimal(invoice.total) - Decimal(invoice.amount_paid)
    amount = Decimal(data.amount).quantize(TWO_PLACES)
    if amount > balance:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                            f"Payment {amount} exceeds balance due {balance}")

    db.add(InvoicePayment(tenant_id=user.tenant_id, invoice_id=invoice.id, amount=amount,
                          paid_at=data.paid_at, method=data.method, reference=data.reference))
    invoice.amount_paid = (Decimal(invoice.amount_paid) + amount).quantize(TWO_PLACES)
    fully_paid = invoice.amount_paid >= Decimal(invoice.total)
    invoice.status = "paid" if fully_paid else "partially_paid"

    write_audit(db, tenant_id=user.tenant_id, user_id=user.id, action="invoice.payment_recorded",
                entity_type="invoice", entity_id=invoice.id,
                meta={"amount": str(amount), "method": data.method, "fully_paid": fully_paid})
    bus.publish(db, DomainEvent(
        name="invoice.paid" if fully_paid else "invoice.partially_paid",
        tenant_id=user.tenant_id, user_id=user.id,
        payload={"invoice_id": invoice.id, "number": invoice.invoice_number, "amount": str(amount)},
    ))
    db.commit()
    return get_invoice(db, user.tenant_id, invoice.id)


def refresh_overdue_statuses(db: Session, tenant_id: int, today: date | None = None) -> int:
    """Mark past-due sent/partially_paid invoices as overdue. Returns count."""
    today = today or date.today()
    invoices = db.scalars(
        select(Invoice).where(
            Invoice.tenant_id == tenant_id,
            Invoice.status.in_(("sent", "partially_paid")),
            Invoice.due_date < today,
        )
    ).all()
    for invoice in invoices:
        invoice.status = "overdue"
    if invoices:
        db.flush()
    return len(invoices)


def receivables_summary(db: Session, tenant_id: int, today: date | None = None) -> ReceivablesSummary:
    today = today or date.today()
    refresh_overdue_statuses(db, tenant_id, today)
    invoices = db.scalars(
        select(Invoice).where(Invoice.tenant_id == tenant_id, Invoice.status != "cancelled")
    ).all()

    outstanding = Decimal("0")
    overdue_total = Decimal("0")
    aging = {"0-30": Decimal("0"), "31-60": Decimal("0"), "61-90": Decimal("0"), "90+": Decimal("0")}
    draft = sent = overdue_count = 0
    paid_this_month = Decimal("0")

    for inv in invoices:
        balance = Decimal(inv.total) - Decimal(inv.amount_paid)
        if inv.status == "draft":
            draft += 1
        elif inv.status in ("sent", "partially_paid"):
            sent += 1
            outstanding += balance
        elif inv.status == "overdue":
            overdue_count += 1
            outstanding += balance
            overdue_total += balance
            days = (today - inv.due_date).days
            bucket = "0-30" if days <= 30 else "31-60" if days <= 60 else "61-90" if days <= 90 else "90+"
            aging[bucket] += balance
        if inv.status == "paid":
            for p in inv.payments:
                if p.paid_at.year == today.year and p.paid_at.month == today.month:
                    paid_this_month += Decimal(p.amount)

    return ReceivablesSummary(
        total_outstanding=outstanding.quantize(TWO_PLACES),
        total_overdue=overdue_total.quantize(TWO_PLACES),
        draft_count=draft,
        sent_count=sent,
        overdue_count=overdue_count,
        paid_this_month=paid_this_month.quantize(TWO_PLACES),
        aging={k: v.quantize(TWO_PLACES) for k, v in aging.items()},
    )


def reminder_template(db: Session, tenant_id: int, invoice_id: int, tone: str = "polite") -> ReminderTemplate:
    invoice = get_invoice(db, tenant_id, invoice_id)
    if invoice.status not in ("sent", "partially_paid", "overdue"):
        raise HTTPException(status.HTTP_409_CONFLICT, "Reminders apply to outstanding invoices only")
    balance = Decimal(invoice.total) - Decimal(invoice.amount_paid)
    days_overdue = (date.today() - invoice.due_date).days
    client_name = invoice.client.name

    if tone == "firm" or days_overdue > 30:
        subject = f"Overdue notice: Invoice {invoice.invoice_number} — ₹{balance:,.2f} outstanding"
        body = (
            f"Dear {client_name},\n\n"
            f"Invoice {invoice.invoice_number} for ₹{balance:,.2f} was due on "
            f"{invoice.due_date:%d %b %Y} and is now {max(days_overdue, 0)} days overdue.\n\n"
            "Please arrange payment at the earliest. If payment has already been made, "
            "kindly share the reference so we can reconcile.\n\nRegards"
        )
    else:
        subject = f"Gentle reminder: Invoice {invoice.invoice_number}"
        body = (
            f"Hi {client_name},\n\n"
            f"Just a friendly reminder that invoice {invoice.invoice_number} "
            f"(₹{balance:,.2f}) is due on {invoice.due_date:%d %b %Y}.\n\n"
            "Please let us know if you have any questions.\n\nThanks!"
        )
    return ReminderTemplate(subject=subject, body=body)
