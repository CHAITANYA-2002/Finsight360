"""Recurring expense and subscription detection.

Heuristic (documented in ml/model_cards/recurring_detection.md):
group debits by (merchant, category); a group is recurring when it has
>= 3 occurrences, a stable interval (median 25–35 days for monthly,
6–8 for weekly, 80–100 for quarterly) and stable amounts
(coefficient of variation < 0.25). Subscriptions are the recurring
subset in subscription-ish categories or with near-identical amounts.
"""

import statistics
from collections import defaultdict
from decimal import Decimal

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.expenses import Transaction
from app.schemas.expenses import RecurringGroup

_SUBSCRIPTION_CATEGORIES = {"subscriptions", "utilities", "insurance", "rent", "emi_payment"}

_INTERVALS = ((6, 8), (25, 35), (80, 100))  # weekly, monthly, quarterly


def _detect_groups(db: Session, tenant_id: int) -> dict[tuple[str, str], list[Transaction]]:
    txns = db.scalars(
        select(Transaction)
        .where(Transaction.tenant_id == tenant_id, Transaction.txn_type == "debit")
        .order_by(Transaction.txn_date)
    ).all()
    groups: dict[tuple[str, str], list[Transaction]] = defaultdict(list)
    for t in txns:
        if t.merchant and t.merchant != "Unknown":
            groups[(t.merchant, t.category)].append(t)
    return groups


def _analyze(members: list[Transaction]) -> tuple[bool, float, float]:
    """Returns (is_recurring, median_interval_days, amount_cv)."""
    if len(members) < 3:
        return False, 0.0, 0.0
    dates = [t.txn_date for t in members]
    gaps = [(b - a).days for a, b in zip(dates, dates[1:]) if (b - a).days > 0]
    if len(gaps) < 2:
        return False, 0.0, 0.0
    median_gap = statistics.median(gaps)
    interval_ok = any(lo <= median_gap <= hi for lo, hi in _INTERVALS)
    amounts = [float(t.amount) for t in members]
    mean_amount = statistics.fmean(amounts)
    cv = (statistics.pstdev(amounts) / mean_amount) if mean_amount else 1.0
    return interval_ok and cv < 0.25, float(median_gap), cv


def refresh_recurring_flags(db: Session, tenant_id: int) -> None:
    """Recompute is_recurring / recurring_group for the whole tenant."""
    db.execute(
        update(Transaction)
        .where(Transaction.tenant_id == tenant_id)
        .values(is_recurring=False, recurring_group=None)
    )
    for (merchant, category), members in _detect_groups(db, tenant_id).items():
        recurring, _, _ = _analyze(members)
        if recurring:
            group_key = f"{merchant}|{category}"[:120]
            db.execute(
                update(Transaction)
                .where(Transaction.id.in_([t.id for t in members]))
                .values(is_recurring=True, recurring_group=group_key)
            )
    db.flush()


def recurring_summary(db: Session, tenant_id: int) -> list[RecurringGroup]:
    result: list[RecurringGroup] = []
    for (merchant, category), members in _detect_groups(db, tenant_id).items():
        recurring, median_gap, cv = _analyze(members)
        if not recurring:
            continue
        amounts = [Decimal(t.amount) for t in members]
        avg = (sum(amounts) / len(amounts)).quantize(Decimal("0.01"))
        result.append(
            RecurringGroup(
                merchant=merchant,
                category=category,
                avg_amount=avg,
                occurrences=len(members),
                interval_days=median_gap,
                last_date=max(t.txn_date for t in members),
                is_subscription=category in _SUBSCRIPTION_CATEGORIES or cv < 0.05,
            )
        )
    result.sort(key=lambda g: g.avg_amount, reverse=True)
    return result


def monthly_recurring_load(db: Session, tenant_id: int) -> Decimal:
    """Approximate committed monthly outflow from recurring groups."""
    total = Decimal("0")
    for group in recurring_summary(db, tenant_id):
        if group.interval_days <= 0:
            continue
        total += group.avg_amount * Decimal("30") / Decimal(str(round(group.interval_days, 2)))
    return total.quantize(Decimal("0.01"))
