from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, require_role
from app.core.events import DomainEvent, bus
from app.models.expenses import Budget, ImportBatch, Transaction
from app.models.tenancy import User
from app.schemas.expenses import (
    BatchOut,
    BudgetIn,
    BudgetStatus,
    ImportResult,
    RecurringGroup,
    TransactionCreate,
    TransactionEdit,
    TransactionOut,
    TransactionUpdate,
)
from app.schemas.platform import CashflowPoint, ForecastPoint
from app.services import import_service, recurring_service, transaction_service
from app.services.audit_service import write_audit

router = APIRouter(prefix="/transactions", tags=["expenses"])


@router.get("", response_model=dict)
def list_transactions(
    category: str | None = None,
    txn_type: str | None = Query(default=None, pattern="^(debit|credit)$"),
    search: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = Query(default=50, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows, total = transaction_service.list_transactions(
        db, user.tenant_id, category=category, txn_type=txn_type, search=search,
        date_from=date_from, date_to=date_to, limit=limit, offset=offset,
    )
    return {"total": total, "items": [TransactionOut.model_validate(r) for r in rows]}


@router.post("", response_model=TransactionOut, status_code=201)
def add_transaction(
    req: TransactionCreate,
    user: User = Depends(require_role("member")),
    db: Session = Depends(get_db),
):
    """Manually record an expense or income — for tracking on your own."""
    return transaction_service.create_manual(db, user, req)


@router.get("/export")
def export_transactions(
    category: str | None = None,
    txn_type: str | None = Query(default=None, pattern="^(debit|credit)$"),
    date_from: date | None = None,
    date_to: date | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Download the workspace's transactions as a CSV file."""
    body = transaction_service.export_csv(
        db, user.tenant_id, category=category, txn_type=txn_type, date_from=date_from, date_to=date_to
    )
    return Response(
        content=body,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=finsight-transactions.csv"},
    )


@router.post("/import", response_model=ImportResult, status_code=201)
async def import_csv(
    file: UploadFile,
    user: User = Depends(require_role("member")),
    db: Session = Depends(get_db),
):
    if file.size and file.size > 5 * 1024 * 1024:
        raise HTTPException(413, "File exceeds the 5 MB limit")
    content = await file.read()
    batch = import_service.import_csv(db, user, file.filename or "upload.csv", content)
    return ImportResult(
        batch_id=batch.id, bank_format=batch.bank_format, row_count=batch.row_count,
        imported_count=batch.imported_count, duplicate_count=batch.duplicate_count,
        error_count=batch.error_count,
    )


@router.get("/imports", response_model=list[BatchOut])
def list_imports(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return list(
        db.scalars(
            select(ImportBatch)
            .where(ImportBatch.tenant_id == user.tenant_id)
            .order_by(ImportBatch.created_at.desc())
            .limit(20)
        )
    )


@router.patch("/{transaction_id}", response_model=TransactionOut)
def recategorize(
    transaction_id: int,
    req: TransactionUpdate,
    user: User = Depends(require_role("member")),
    db: Session = Depends(get_db),
):
    txn = db.scalar(
        select(Transaction).where(
            Transaction.tenant_id == user.tenant_id, Transaction.id == transaction_id
        )
    )
    if txn is None:
        raise HTTPException(404, "Transaction not found")
    old = txn.category
    txn.category = req.category
    txn.category_source = "user"
    write_audit(db, tenant_id=user.tenant_id, user_id=user.id, action="transaction.recategorized",
                entity_type="transaction", entity_id=txn.id, meta={"from": old, "to": req.category})
    db.commit()
    return txn


@router.put("/{transaction_id}", response_model=TransactionOut)
def edit_transaction(
    transaction_id: int,
    req: TransactionEdit,
    user: User = Depends(require_role("member")),
    db: Session = Depends(get_db),
):
    """Edit any field of a transaction — fix a wrong amount, date, or note."""
    return transaction_service.edit_transaction(db, user, transaction_id, req)


@router.delete("/{transaction_id}", status_code=204)
def delete_transaction(
    transaction_id: int,
    user: User = Depends(require_role("member")),
    db: Session = Depends(get_db),
):
    """Delete a transaction — remove a mistaken or duplicate entry."""
    transaction_service.delete_transaction(db, user, transaction_id)


@router.get("/cashflow", response_model=list[CashflowPoint])
def cashflow(
    months: int = Query(default=6, le=24),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return transaction_service.monthly_cashflow(db, user.tenant_id, months)


@router.get("/forecast", response_model=list[ForecastPoint])
def forecast(
    horizon: int = Query(default=3, le=6),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return transaction_service.forecast_cashflow(db, user.tenant_id, horizon)


@router.get("/anomalies")
def anomalies(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return transaction_service.detect_anomalies(db, user.tenant_id)


@router.get("/recurring", response_model=list[RecurringGroup])
def recurring(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return recurring_service.recurring_summary(db, user.tenant_id)


@router.get("/spending", response_model=dict[str, Decimal])
def spending(
    month: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return transaction_service.spending_by_category(db, user.tenant_id, month)


# --- budgets ---------------------------------------------------------------

budget_router = APIRouter(prefix="/budgets", tags=["budgets"])


@budget_router.get("", response_model=list[BudgetStatus])
def budget_statuses(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return transaction_service.budget_statuses(db, user.tenant_id)


@budget_router.put("", response_model=BudgetStatus, status_code=201)
def upsert_budget(
    req: BudgetIn,
    user: User = Depends(require_role("member")),
    db: Session = Depends(get_db),
):
    budget = db.scalar(
        select(Budget).where(Budget.tenant_id == user.tenant_id, Budget.category == req.category)
    )
    if budget is None:
        budget = Budget(tenant_id=user.tenant_id, category=req.category, monthly_limit=req.monthly_limit)
        db.add(budget)
    else:
        budget.monthly_limit = req.monthly_limit
    db.flush()
    write_audit(db, tenant_id=user.tenant_id, user_id=user.id, action="budget.upserted",
                entity_type="budget", entity_id=budget.id,
                meta={"category": req.category, "limit": str(req.monthly_limit)})
    bus.publish(db, DomainEvent(name="budget.changed", tenant_id=user.tenant_id, user_id=user.id))
    db.commit()
    return next(
        s for s in transaction_service.budget_statuses(db, user.tenant_id) if s.category == req.category
    )


@budget_router.delete("/{budget_id}", status_code=204)
def delete_budget(
    budget_id: int,
    user: User = Depends(require_role("member")),
    db: Session = Depends(get_db),
):
    budget = db.scalar(
        select(Budget).where(Budget.tenant_id == user.tenant_id, Budget.id == budget_id)
    )
    if budget is None:
        raise HTTPException(404, "Budget not found")
    write_audit(db, tenant_id=user.tenant_id, user_id=user.id, action="budget.deleted",
                entity_type="budget", entity_id=budget.id, meta={"category": budget.category})
    db.delete(budget)
    db.commit()
