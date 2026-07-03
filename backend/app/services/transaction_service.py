"""Transaction queries, manual CRUD, cashflow analytics, anomaly detection,
forecasting, and export."""

import csv
import hashlib
import io
import uuid
from datetime import date
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.core.events import DomainEvent, bus
from app.models.expenses import Budget, Transaction
from app.models.tenancy import User
from app.schemas.expenses import BudgetStatus, TransactionCreate, TransactionEdit
from app.schemas.platform import CashflowPoint, ForecastPoint
from app.services import categorization
from app.services.audit_service import write_audit

TWO_PLACES = Decimal("0.01")


def _dec(value) -> Decimal:
    return Decimal(str(value or 0)).quantize(TWO_PLACES)


def base_query(tenant_id: int) -> Select:
    return select(Transaction).where(Transaction.tenant_id == tenant_id)


def _manual_row_hash(tenant_id: int) -> str:
    """Manual entries get a unique hash so legitimate same-day/same-amount
    entries (two ₹200 chais) are never falsely deduped against each other."""
    return hashlib.sha256(f"manual|{tenant_id}|{uuid.uuid4()}".encode()).hexdigest()


def get_transaction(db: Session, tenant_id: int, transaction_id: int) -> Transaction:
    txn = db.scalar(
        select(Transaction).where(Transaction.tenant_id == tenant_id, Transaction.id == transaction_id)
    )
    if txn is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transaction not found")
    return txn


def create_manual(db: Session, user: User, data: TransactionCreate) -> Transaction:
    merchant = data.merchant or categorization.extract_merchant(data.description)
    if data.category:
        category, source = data.category, "user"
    else:
        category, source = categorization.categorize(data.description, merchant, data.txn_type)
    txn = Transaction(
        tenant_id=user.tenant_id,
        import_batch_id=None,
        txn_date=data.txn_date,
        description=data.description,
        merchant=merchant,
        category=category,
        category_source=source,
        amount=_dec(data.amount),
        txn_type=data.txn_type,
        account_name=data.account_name,
        row_hash=_manual_row_hash(user.tenant_id),
    )
    db.add(txn)
    db.flush()
    write_audit(db, tenant_id=user.tenant_id, user_id=user.id, action="transaction.created",
                entity_type="transaction", entity_id=txn.id,
                meta={"amount": str(txn.amount), "type": txn.txn_type, "category": category})
    _after_transaction_change(db, user, "transaction.created")
    db.commit()
    db.refresh(txn)
    return txn


def edit_transaction(db: Session, user: User, transaction_id: int, data: TransactionEdit) -> Transaction:
    txn = get_transaction(db, user.tenant_id, transaction_id)
    fields = data.model_dump(exclude_none=True)
    if not fields:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "No fields to update")
    for key, value in fields.items():
        setattr(txn, key, _dec(value) if key == "amount" else value)
    if "category" in fields:
        txn.category_source = "user"
    write_audit(db, tenant_id=user.tenant_id, user_id=user.id, action="transaction.edited",
                entity_type="transaction", entity_id=txn.id, meta={"fields": list(fields.keys())})
    _after_transaction_change(db, user, "transaction.edited")
    db.commit()
    db.refresh(txn)
    return txn


def delete_transaction(db: Session, user: User, transaction_id: int) -> None:
    txn = get_transaction(db, user.tenant_id, transaction_id)
    write_audit(db, tenant_id=user.tenant_id, user_id=user.id, action="transaction.deleted",
                entity_type="transaction", entity_id=txn.id,
                meta={"amount": str(txn.amount), "description": txn.description[:80]})
    db.delete(txn)
    _after_transaction_change(db, user, "transaction.deleted")
    db.commit()


def _after_transaction_change(db: Session, user: User, event_name: str) -> None:
    """Shared side effects: refresh recurring flags, publish so health &
    insights recompute. Keeps manual edits as 'alive' as CSV imports."""
    from app.services.recurring_service import refresh_recurring_flags

    refresh_recurring_flags(db, user.tenant_id)
    bus.publish(db, DomainEvent(name="transactions.imported", tenant_id=user.tenant_id,
                                user_id=user.id, payload={"trigger": event_name}))


def export_csv(
    db: Session,
    tenant_id: int,
    *,
    category: str | None = None,
    txn_type: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> str:
    """Export the tenant's transactions as CSV for their own records."""
    rows, _ = list_transactions(
        db, tenant_id, category=category, txn_type=txn_type,
        date_from=date_from, date_to=date_to, limit=100_000, offset=0,
    )
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["Date", "Description", "Merchant", "Category", "Type", "Amount", "Account", "Recurring"])
    for t in rows:
        writer.writerow([
            t.txn_date.isoformat(), t.description, t.merchant, t.category,
            t.txn_type, f"{t.amount}", t.account_name, "yes" if t.is_recurring else "no",
        ])
    return buffer.getvalue()


def list_transactions(
    db: Session,
    tenant_id: int,
    *,
    category: str | None = None,
    txn_type: str | None = None,
    search: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[Transaction], int]:
    q = base_query(tenant_id)
    if category:
        q = q.where(Transaction.category == category)
    if txn_type:
        q = q.where(Transaction.txn_type == txn_type)
    if search:
        pattern = f"%{search.lower()}%"
        q = q.where(
            func.lower(Transaction.description).like(pattern) | func.lower(Transaction.merchant).like(pattern)
        )
    if date_from:
        q = q.where(Transaction.txn_date >= date_from)
    if date_to:
        q = q.where(Transaction.txn_date <= date_to)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = list(
        db.scalars(q.order_by(Transaction.txn_date.desc(), Transaction.id.desc()).limit(limit).offset(offset))
    )
    return rows, total


# Monthly bucketing happens in Python rather than SQL: dialect-portable
# (SQLite strftime vs PostgreSQL to_char) and fine at V1 data volumes.
def monthly_cashflow(db: Session, tenant_id: int, months: int = 6) -> list[CashflowPoint]:
    rows = db.execute(
        select(Transaction.txn_date, Transaction.amount, Transaction.txn_type).where(
            Transaction.tenant_id == tenant_id
        )
    ).all()
    buckets: dict[str, dict[str, Decimal]] = {}
    for txn_date, amount, txn_type in rows:
        key = f"{txn_date.year:04d}-{txn_date.month:02d}"
        bucket = buckets.setdefault(key, {"inflow": Decimal("0"), "outflow": Decimal("0")})
        bucket["inflow" if txn_type == "credit" else "outflow"] += Decimal(amount)
    points = [
        CashflowPoint(
            month=month,
            inflow=values["inflow"].quantize(TWO_PLACES),
            outflow=values["outflow"].quantize(TWO_PLACES),
            net=(values["inflow"] - values["outflow"]).quantize(TWO_PLACES),
        )
        for month, values in sorted(buckets.items())
    ]
    return points[-months:]


def spending_by_category(db: Session, tenant_id: int, month: str | None = None) -> dict[str, Decimal]:
    q = select(Transaction.category, func.sum(Transaction.amount)).where(
        Transaction.tenant_id == tenant_id, Transaction.txn_type == "debit"
    )
    rows = db.execute(q.group_by(Transaction.category)).all() if month is None else None
    if month is not None:
        year, mon = (int(p) for p in month.split("-"))
        start = date(year, mon, 1)
        end = date(year + (mon == 12), (mon % 12) + 1, 1)
        rows = db.execute(
            q.where(Transaction.txn_date >= start, Transaction.txn_date < end).group_by(Transaction.category)
        ).all()
    return {category: _dec(total) for category, total in rows}


def budget_statuses(db: Session, tenant_id: int, today: date | None = None) -> list[BudgetStatus]:
    today = today or date.today()
    month_key = f"{today.year:04d}-{today.month:02d}"
    spent_by_category = spending_by_category(db, tenant_id, month=month_key)
    budgets = db.scalars(select(Budget).where(Budget.tenant_id == tenant_id)).all()
    statuses = []
    # pro-rata check: past this fraction of the month, spend should be proportional
    day_fraction = today.day / 30.0
    for b in budgets:
        spent = spent_by_category.get(b.category, Decimal("0"))
        limit = Decimal(b.monthly_limit)
        utilization = float(spent / limit * 100) if limit else 0.0
        statuses.append(
            BudgetStatus(
                id=b.id,
                category=b.category,
                monthly_limit=limit.quantize(TWO_PLACES),
                spent=spent.quantize(TWO_PLACES),
                remaining=(limit - spent).quantize(TWO_PLACES),
                utilization_pct=round(utilization, 1),
                on_track=utilization <= max(day_fraction * 100 * 1.15, 20.0),
            )
        )
    statuses.sort(key=lambda s: s.utilization_pct, reverse=True)
    return statuses


# --- anomaly detection ----------------------------------------------------
# Robust z-score (median / MAD) per category over debit history. A txn is
# anomalous when |z| > 3.5 and the amount is material (> 1% of monthly
# outflow). Documented in ml/model_cards/anomaly_detection.md.


def detect_anomalies(db: Session, tenant_id: int, lookback_days: int = 120) -> list[dict]:
    import statistics

    txns = db.scalars(
        select(Transaction)
        .where(Transaction.tenant_id == tenant_id, Transaction.txn_type == "debit")
        .order_by(Transaction.txn_date)
    ).all()
    if len(txns) < 10:
        return []

    by_category: dict[str, list[Transaction]] = {}
    for t in txns:
        by_category.setdefault(t.category, []).append(t)

    total_outflow = sum(float(t.amount) for t in txns)
    months_span = max(1.0, (txns[-1].txn_date - txns[0].txn_date).days / 30.0)
    monthly_outflow = total_outflow / months_span
    materiality_floor = monthly_outflow * 0.01

    cutoff_ord = txns[-1].txn_date.toordinal() - lookback_days
    anomalies = []
    for category, members in by_category.items():
        if len(members) < 5:
            continue
        amounts = [float(t.amount) for t in members]
        med = statistics.median(amounts)
        mad = statistics.median([abs(a - med) for a in amounts])
        if mad == 0:
            continue
        for t in members:
            if t.txn_date.toordinal() < cutoff_ord:
                continue
            z = 0.6745 * (float(t.amount) - med) / mad
            if z > 3.5 and float(t.amount) > materiality_floor:
                anomalies.append(
                    {
                        "transaction_id": t.id,
                        "date": t.txn_date.isoformat(),
                        "merchant": t.merchant,
                        "category": category,
                        "amount": float(t.amount),
                        "typical_amount": round(med, 2),
                        "z_score": round(z, 2),
                    }
                )
    anomalies.sort(key=lambda a: a["z_score"], reverse=True)
    return anomalies[:20]


# --- cashflow forecast ----------------------------------------------------
# Holt's linear exponential smoothing over monthly net cashflow, pure
# Python. Parameters chosen by grid search in ml/train_forecaster.py; the
# interval is +/- 1.28 * RMSE of one-step-ahead errors (~80% band).

HOLT_ALPHA = 0.5
HOLT_BETA = 0.3


def forecast_cashflow(db: Session, tenant_id: int, horizon: int = 3) -> list[ForecastPoint]:
    history = monthly_cashflow(db, tenant_id, months=24)
    if len(history) < 4:
        return []
    series = [float(p.net) for p in history]

    level, trend = series[0], series[1] - series[0]
    errors = []
    for value in series[1:]:
        forecast = level + trend
        errors.append(value - forecast)
        new_level = HOLT_ALPHA * value + (1 - HOLT_ALPHA) * (level + trend)
        trend = HOLT_BETA * (new_level - level) + (1 - HOLT_BETA) * trend
        level = new_level

    rmse = (sum(e * e for e in errors) / len(errors)) ** 0.5
    last_year, last_month = (int(p) for p in history[-1].month.split("-"))
    points = []
    for step in range(1, horizon + 1):
        month_index = last_month + step
        year = last_year + (month_index - 1) // 12
        month = (month_index - 1) % 12 + 1
        projected = level + trend * step
        band = 1.28 * rmse * (step**0.5)
        points.append(
            ForecastPoint(
                month=f"{year:04d}-{month:02d}",
                projected_net=_dec(projected),
                lower=_dec(projected - band),
                upper=_dec(projected + band),
            )
        )
    return points
