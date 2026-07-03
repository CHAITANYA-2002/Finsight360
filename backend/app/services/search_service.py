"""Global search across transactions, invoices, clients, loans, holdings."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.expenses import Transaction
from app.models.invoicing import Client, Invoice
from app.models.investing import Holding
from app.models.lending import Loan
from app.schemas.platform import SearchResult


def global_search(db: Session, tenant_id: int, query: str, limit_per_type: int = 5) -> list[SearchResult]:
    q = query.strip().lower()
    if len(q) < 2:
        return []
    pattern = f"%{q}%"
    results: list[SearchResult] = []

    for t in db.scalars(
        select(Transaction)
        .where(
            Transaction.tenant_id == tenant_id,
            func.lower(Transaction.description).like(pattern)
            | func.lower(Transaction.merchant).like(pattern),
        )
        .order_by(Transaction.txn_date.desc())
        .limit(limit_per_type)
    ):
        sign = "-" if t.txn_type == "debit" else "+"
        results.append(SearchResult(
            entity_type="transaction", entity_id=t.id, title=t.merchant or t.description[:50],
            subtitle=f"{t.txn_date} · {sign}₹{t.amount:,.2f} · {t.category.replace('_', ' ')}",
            url="/expenses",
        ))

    for c in db.scalars(
        select(Client)
        .where(Client.tenant_id == tenant_id, func.lower(Client.name).like(pattern))
        .limit(limit_per_type)
    ):
        results.append(SearchResult(
            entity_type="client", entity_id=c.id, title=c.name,
            subtitle=c.email or "client", url="/invoices",
        ))

    for i in db.scalars(
        select(Invoice)
        .where(Invoice.tenant_id == tenant_id, func.lower(Invoice.invoice_number).like(pattern))
        .limit(limit_per_type)
    ):
        results.append(SearchResult(
            entity_type="invoice", entity_id=i.id, title=i.invoice_number,
            subtitle=f"{i.status} · ₹{i.total:,.2f}", url=f"/invoices/{i.id}",
        ))

    for ln in db.scalars(
        select(Loan)
        .where(
            Loan.tenant_id == tenant_id,
            func.lower(Loan.name).like(pattern) | func.lower(Loan.lender).like(pattern),
        )
        .limit(limit_per_type)
    ):
        results.append(SearchResult(
            entity_type="loan", entity_id=ln.id, title=ln.name,
            subtitle=f"{ln.lender} · ₹{ln.principal:,.0f} @ {ln.annual_rate}%", url="/loans",
        ))

    for h in db.scalars(
        select(Holding)
        .where(
            Holding.tenant_id == tenant_id,
            func.lower(Holding.symbol).like(pattern) | func.lower(Holding.name).like(pattern),
        )
        .limit(limit_per_type)
    ):
        results.append(SearchResult(
            entity_type="holding", entity_id=h.id, title=h.symbol,
            subtitle=f"{h.name or h.asset_class} · qty {h.quantity}", url="/investments",
        ))

    return results
