from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.deps import get_current_user, require_role
from app.models.invoicing import Client, Invoice
from app.models.tenancy import User
from app.schemas.invoicing import (
    ClientIn,
    ClientOut,
    InvoiceIn,
    InvoiceOut,
    PaymentIn,
    ReceivablesSummary,
    ReminderTemplate,
)
from app.services import invoice_service
from app.services.audit_service import write_audit

router = APIRouter(prefix="/invoices", tags=["invoicing"])
client_router = APIRouter(prefix="/clients", tags=["invoicing"])


# --- clients ---------------------------------------------------------------

@client_router.get("", response_model=list[ClientOut])
def list_clients(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return list(db.scalars(select(Client).where(Client.tenant_id == user.tenant_id).order_by(Client.name)))


@client_router.post("", response_model=ClientOut, status_code=201)
def create_client(
    req: ClientIn,
    user: User = Depends(require_role("accountant")),
    db: Session = Depends(get_db),
):
    duplicate = db.scalar(
        select(Client).where(Client.tenant_id == user.tenant_id, Client.name == req.name)
    )
    if duplicate:
        raise HTTPException(409, "A client with this name already exists")
    client = Client(tenant_id=user.tenant_id, **req.model_dump())
    db.add(client)
    db.flush()
    write_audit(db, tenant_id=user.tenant_id, user_id=user.id, action="client.created",
                entity_type="client", entity_id=client.id, meta={"name": client.name})
    db.commit()
    return client


@client_router.put("/{client_id}", response_model=ClientOut)
def update_client(
    client_id: int,
    req: ClientIn,
    user: User = Depends(require_role("accountant")),
    db: Session = Depends(get_db),
):
    client = db.scalar(
        select(Client).where(Client.tenant_id == user.tenant_id, Client.id == client_id)
    )
    if client is None:
        raise HTTPException(404, "Client not found")
    for field, value in req.model_dump().items():
        setattr(client, field, value)
    write_audit(db, tenant_id=user.tenant_id, user_id=user.id, action="client.updated",
                entity_type="client", entity_id=client.id, meta={"name": client.name})
    db.commit()
    return client


# --- invoices --------------------------------------------------------------

@router.get("", response_model=list[InvoiceOut])
def list_invoices(
    status_filter: str | None = Query(default=None, alias="status"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    invoice_service.refresh_overdue_statuses(db, user.tenant_id)
    db.commit()
    q = (
        select(Invoice)
        .options(selectinload(Invoice.items))
        .where(Invoice.tenant_id == user.tenant_id)
    )
    if status_filter:
        q = q.where(Invoice.status == status_filter)
    return list(db.scalars(q.order_by(Invoice.issue_date.desc(), Invoice.id.desc())))


@router.get("/receivables", response_model=ReceivablesSummary)
def receivables(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    summary = invoice_service.receivables_summary(db, user.tenant_id)
    db.commit()  # persists any overdue status refresh
    return summary


@router.get("/{invoice_id}", response_model=InvoiceOut)
def get_invoice(invoice_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return invoice_service.get_invoice(db, user.tenant_id, invoice_id)


@router.post("", response_model=InvoiceOut, status_code=201)
def create_invoice(
    req: InvoiceIn,
    user: User = Depends(require_role("accountant")),
    db: Session = Depends(get_db),
):
    return invoice_service.create_invoice(db, user, req)


@router.put("/{invoice_id}", response_model=InvoiceOut)
def update_invoice(
    invoice_id: int,
    req: InvoiceIn,
    user: User = Depends(require_role("accountant")),
    db: Session = Depends(get_db),
):
    return invoice_service.update_invoice(db, user, invoice_id, req)


@router.post("/{invoice_id}/send", response_model=InvoiceOut)
def send_invoice(
    invoice_id: int,
    user: User = Depends(require_role("accountant")),
    db: Session = Depends(get_db),
):
    return invoice_service.send_invoice(db, user, invoice_id)


@router.post("/{invoice_id}/cancel", response_model=InvoiceOut)
def cancel_invoice(
    invoice_id: int,
    user: User = Depends(require_role("accountant")),
    db: Session = Depends(get_db),
):
    return invoice_service.cancel_invoice(db, user, invoice_id)


@router.post("/{invoice_id}/payments", response_model=InvoiceOut)
def record_payment(
    invoice_id: int,
    req: PaymentIn,
    user: User = Depends(require_role("accountant")),
    db: Session = Depends(get_db),
):
    return invoice_service.record_payment(db, user, invoice_id, req)


@router.get("/{invoice_id}/reminder", response_model=ReminderTemplate)
def reminder(
    invoice_id: int,
    tone: str = Query(default="polite", pattern="^(polite|firm)$"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return invoice_service.reminder_template(db, user.tenant_id, invoice_id, tone)
