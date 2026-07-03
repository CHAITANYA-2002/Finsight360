"""Bank CSV format registry.

Each format declares its header signature and how to map a row to the
normalized transaction shape: (date, description, amount, txn_type).
Detection matches the uploaded header against each signature; the generic
format is the documented fallback.
"""

import csv
import io
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation


@dataclass
class NormalizedRow:
    txn_date: date
    description: str
    amount: Decimal  # positive
    txn_type: str  # debit | credit


class RowParseError(ValueError):
    pass


def _parse_date(value: str, formats: tuple[str, ...]) -> date:
    value = value.strip()
    for fmt in formats:
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    raise RowParseError(f"unparseable date: {value!r}")


def _parse_amount(value: str) -> Decimal:
    cleaned = value.replace(",", "").replace("₹", "").replace("INR", "").strip()
    if not cleaned:
        return Decimal("0")
    try:
        return Decimal(cleaned).quantize(Decimal("0.01"))
    except InvalidOperation as exc:
        raise RowParseError(f"unparseable amount: {value!r}") from exc


DATE_FORMATS = ("%d/%m/%Y", "%d/%m/%y", "%d-%m-%Y", "%d-%b-%Y", "%d-%b-%y", "%Y-%m-%d", "%d %b %Y")


@dataclass
class BankFormat:
    key: str
    display_name: str
    # lowercase header names that must all be present to detect this format
    signature: tuple[str, ...]
    date_col: str
    description_col: str
    debit_col: str | None
    credit_col: str | None
    amount_col: str | None = None  # single signed column (generic format)
    type_col: str | None = None

    def matches(self, headers: list[str]) -> bool:
        header_set = {h.strip().lower() for h in headers}
        return all(sig in header_set for sig in self.signature)

    def parse_row(self, row: dict[str, str]) -> NormalizedRow | None:
        get = lambda col: (row.get(col) or "").strip()  # noqa: E731
        raw_date = get(self.date_col)
        description = get(self.description_col)
        if not raw_date and not description:
            return None  # blank / footer row
        txn_date = _parse_date(raw_date, DATE_FORMATS)

        if self.amount_col:
            amount = _parse_amount(get(self.amount_col))
            if self.type_col:
                txn_type = "credit" if get(self.type_col).lower().startswith("c") else "debit"
            else:
                txn_type = "credit" if amount > 0 else "debit"
            amount = abs(amount)
        else:
            debit = _parse_amount(get(self.debit_col)) if self.debit_col else Decimal("0")
            credit = _parse_amount(get(self.credit_col)) if self.credit_col else Decimal("0")
            if debit > 0:
                amount, txn_type = debit, "debit"
            elif credit > 0:
                amount, txn_type = credit, "credit"
            else:
                return None  # zero-amount informational row
        if amount == 0:
            return None
        return NormalizedRow(txn_date=txn_date, description=description, amount=amount, txn_type=txn_type)


FORMATS: list[BankFormat] = [
    BankFormat(
        key="hdfc",
        display_name="HDFC Bank",
        signature=("date", "narration", "withdrawal amt.", "deposit amt."),
        date_col="Date", description_col="Narration",
        debit_col="Withdrawal Amt.", credit_col="Deposit Amt.",
    ),
    BankFormat(
        key="icici",
        display_name="ICICI Bank",
        signature=("transaction date", "transaction remarks", "withdrawal amount (inr )", "deposit amount (inr )"),
        date_col="Transaction Date", description_col="Transaction Remarks",
        debit_col="Withdrawal Amount (INR )", credit_col="Deposit Amount (INR )",
    ),
    BankFormat(
        key="sbi",
        display_name="State Bank of India",
        signature=("txn date", "description", "debit", "credit"),
        date_col="Txn Date", description_col="Description",
        debit_col="Debit", credit_col="Credit",
    ),
    BankFormat(
        key="axis",
        display_name="Axis Bank",
        signature=("tran date", "particulars", "dr", "cr"),
        date_col="Tran Date", description_col="Particulars",
        debit_col="DR", credit_col="CR",
    ),
    BankFormat(
        key="generic",
        display_name="Generic (date, description, amount, type)",
        signature=("date", "description", "amount"),
        date_col="Date", description_col="Description",
        debit_col=None, credit_col=None,
        amount_col="Amount", type_col="Type",
    ),
]


def detect_format(headers: list[str]) -> BankFormat | None:
    # generic last: its signature is a subset of several bank exports
    for fmt in FORMATS:
        if fmt.key != "generic" and fmt.matches(headers):
            return fmt
    generic = next(f for f in FORMATS if f.key == "generic")
    return generic if generic.matches(headers) else None


def read_csv_rows(content: bytes) -> tuple[list[str], list[dict[str, str]]]:
    """Decode and parse CSV bytes, skipping pre-header banner lines that
    Indian bank exports often include."""
    text = content.decode("utf-8-sig", errors="replace")
    lines = text.splitlines()
    # find the first line that looks like a header any format recognizes
    header_index = 0
    for i, line in enumerate(lines[:30]):
        candidate = next(csv.reader([line]))
        if any(f.matches(candidate) for f in FORMATS):
            header_index = i
            break
    reader = csv.DictReader(io.StringIO("\n".join(lines[header_index:])))
    headers = reader.fieldnames or []
    rows = [row for row in reader if any((v or "").strip() for v in row.values())]
    return list(headers), rows
