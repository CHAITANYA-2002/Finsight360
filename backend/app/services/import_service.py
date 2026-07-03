"""CSV import pipeline.

Two duplicate guards, both content-addressed:
- batch level: the same file (SHA-256 of bytes) cannot be imported twice
  per tenant;
- row level: a normalized row hash (date|description|amount|type) is unique
  per tenant, so overlapping statement exports don't double-count.
"""

import hashlib

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.events import DomainEvent, bus
from app.models.expenses import ImportBatch, Transaction
from app.models.tenancy import User
from app.services import categorization
from app.services.bank_formats import RowParseError, detect_format, read_csv_rows
from app.services.audit_service import write_audit


def _row_hash(tenant_id: int, txn_date, description: str, amount, txn_type: str) -> str:
    raw = f"{tenant_id}|{txn_date.isoformat()}|{description.strip().lower()}|{amount}|{txn_type}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def import_csv(db: Session, user: User, filename: str, content: bytes) -> ImportBatch:
    if not content.strip():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "The uploaded file is empty")

    content_hash = hashlib.sha256(content).hexdigest()
    already = db.scalar(
        select(ImportBatch).where(
            ImportBatch.tenant_id == user.tenant_id, ImportBatch.content_hash == content_hash
        )
    )
    if already:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"This file was already imported on {already.created_at:%d %b %Y} (batch #{already.id})",
        )

    headers, rows = read_csv_rows(content)
    fmt = detect_format(headers)
    if fmt is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Unrecognized CSV format. Supported: HDFC, ICICI, SBI, Axis, or generic "
            "(Date, Description, Amount[, Type]) columns.",
        )

    batch = ImportBatch(
        tenant_id=user.tenant_id,
        user_id=user.id,
        filename=filename[:255],
        bank_format=fmt.key,
        content_hash=content_hash,
        row_count=len(rows),
    )
    db.add(batch)
    db.flush()

    seen_hashes: set[str] = set()
    imported = duplicates = errors = 0
    for raw_row in rows:
        try:
            normalized = fmt.parse_row(raw_row)
        except RowParseError:
            errors += 1
            continue
        if normalized is None:
            continue

        row_hash = _row_hash(
            user.tenant_id, normalized.txn_date, normalized.description, normalized.amount, normalized.txn_type
        )
        if row_hash in seen_hashes:
            duplicates += 1
            continue
        exists = db.scalar(
            select(Transaction.id).where(
                Transaction.tenant_id == user.tenant_id, Transaction.row_hash == row_hash
            )
        )
        if exists:
            duplicates += 1
            continue
        seen_hashes.add(row_hash)

        merchant = categorization.extract_merchant(normalized.description)
        category, source = categorization.categorize(normalized.description, merchant, normalized.txn_type)
        db.add(
            Transaction(
                tenant_id=user.tenant_id,
                import_batch_id=batch.id,
                txn_date=normalized.txn_date,
                description=normalized.description,
                merchant=merchant,
                category=category,
                category_source=source,
                amount=normalized.amount,
                txn_type=normalized.txn_type,
                row_hash=row_hash,
            )
        )
        imported += 1

    batch.imported_count = imported
    batch.duplicate_count = duplicates
    batch.error_count = errors
    db.flush()

    write_audit(
        db,
        tenant_id=user.tenant_id,
        user_id=user.id,
        action="transactions.imported",
        entity_type="import_batch",
        entity_id=batch.id,
        meta={"file": batch.filename, "format": fmt.key, "imported": imported, "duplicates": duplicates},
    )
    if imported:
        # refresh recurring flags, then let subscribers react (health, insights, notification)
        from app.services.recurring_service import refresh_recurring_flags

        refresh_recurring_flags(db, user.tenant_id)
        bus.publish(
            db,
            DomainEvent(
                name="transactions.imported",
                tenant_id=user.tenant_id,
                user_id=user.id,
                payload={"batch_id": batch.id, "imported": imported},
            ),
        )
    db.commit()
    return batch
