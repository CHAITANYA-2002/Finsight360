"""Deterministic demo dataset.

Creates a freelancer workspace (demo@finsight360.in / demo1234) with ~9
months of realistic Indian financial life: salary + client income, rent,
subscriptions, groceries, an anomalous spend, budgets, invoices across the
lifecycle, two loans, a portfolio with 180 days of price history, then
triggers the event chain so health score and insights are ready on login.

Run: python -m app.seed.demo   (or SEED_ON_STARTUP=true)
"""

import hashlib
import logging
import random
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select

from app.core.database import SessionLocal, init_db
from app.core.events import DomainEvent, bus
from app.models.expenses import Budget, Transaction
from app.models.goals import GoalContribution, SavingsGoal
from app.models.investing import AssetPrice, Holding, Portfolio
from app.models.invoicing import Client, Invoice, InvoiceItem, InvoicePayment
from app.models.lending import Loan
from app.models.tenancy import Tenant, User
from app.core.security import hash_password
from app.services import categorization
from app.services.event_wiring import wire_events
from app.services.recurring_service import refresh_recurring_flags

logger = logging.getLogger("finsight.seed")

DEMO_EMAIL = "demo@finsight360.in"
DEMO_PASSWORD = "demo1234"

rng = random.Random(42)  # deterministic


def _row_hash(tenant_id: int, txn_date: date, description: str, amount: Decimal, txn_type: str) -> str:
    raw = f"{tenant_id}|{txn_date.isoformat()}|{description.strip().lower()}|{amount}|{txn_type}"
    return hashlib.sha256(raw.encode()).hexdigest()


def _txn(tenant_id: int, d: date, description: str, amount: float, txn_type: str) -> Transaction:
    amt = Decimal(str(round(amount, 2)))
    merchant = categorization.extract_merchant(description)
    category, source = categorization.categorize(description, merchant, txn_type)
    return Transaction(
        tenant_id=tenant_id, txn_date=d, description=description, merchant=merchant,
        category=category, category_source=source, amount=amt, txn_type=txn_type,
        row_hash=_row_hash(tenant_id, d, description, amt, txn_type),
    )


def seed_demo() -> None:
    init_db()
    wire_events()
    db = SessionLocal()
    try:
        if db.scalar(select(User).where(User.email == DEMO_EMAIL)):
            logger.info("demo workspace already present, skipping seed")
            return

        tenant = Tenant(name="Meera Design Studio", kind="freelancer")
        db.add(tenant)
        db.flush()
        owner = User(
            tenant_id=tenant.id, email=DEMO_EMAIL, password_hash=hash_password(DEMO_PASSWORD),
            full_name="Meera Sharma", role="owner", monthly_income=Decimal("185000"),
        )
        db.add(owner)
        db.flush()

        today = date.today()
        first_of_month = today.replace(day=1)

        # --- 9 months of transactions -----------------------------------
        txns: list[Transaction] = []
        for months_back in range(9, 0, -1):
            # anchor: first day of that month
            anchor = (first_of_month - timedelta(days=1)).replace(day=1)
            for _ in range(months_back - 1):
                anchor = (anchor - timedelta(days=1)).replace(day=1)

            def on(day: int, base: date = anchor) -> date:
                return base.replace(day=min(day, 28))

            # income
            txns.append(_txn(tenant.id, on(1), "NEFT-N00231-PIXELWORKS MEDIA SALARY", 125000, "credit"))
            if months_back % 2 == 0:
                txns.append(_txn(tenant.id, on(12), "IMPS-P2A-CLIENT PAYMENT-BRANDCRAFT INVOICE", 60000 + rng.randint(-8000, 12000), "credit"))
            # fixed obligations
            txns.append(_txn(tenant.id, on(2), "UPI-NOBROKER RENT PAYMENT-9812@ybl", 32000, "debit"))
            txns.append(_txn(tenant.id, on(5), "ACH-D-BAJAJ FIN EMI-403992", 14500, "debit"))
            txns.append(_txn(tenant.id, on(3), "UPI-NETFLIX-AUTOPAY@icici", 649, "debit"))
            txns.append(_txn(tenant.id, on(4), "UPI-SPOTIFY-AUTOPAY@hdfc", 119, "debit"))
            txns.append(_txn(tenant.id, on(7), "ACH-D-LIC PREMIUM-88231", 4200, "debit"))
            txns.append(_txn(tenant.id, on(9), "UPI-AIRTEL-POSTPAID@axl", 999 + rng.randint(-50, 80), "debit"))
            txns.append(_txn(tenant.id, on(10), "POS 522110 BESCOM ELECTRICITY", 1800 + rng.randint(-400, 900), "debit"))
            # SIP
            txns.append(_txn(tenant.id, on(6), "ACH-D-GROWW SIP NIFTY INDEX", 15000, "debit"))
            # variable living
            for _ in range(rng.randint(6, 9)):
                txns.append(_txn(tenant.id, on(rng.randint(1, 28)), "UPI-SWIGGY-ORDER@ybl", rng.randint(180, 720), "debit"))
            for _ in range(rng.randint(3, 5)):
                txns.append(_txn(tenant.id, on(rng.randint(1, 28)), "UPI-BLINKIT-GROCERY@ok", rng.randint(400, 1600), "debit"))
            for _ in range(rng.randint(2, 4)):
                txns.append(_txn(tenant.id, on(rng.randint(1, 28)), "UPI-UBER-TRIP@paytm", rng.randint(120, 480), "debit"))
            txns.append(_txn(tenant.id, on(rng.randint(8, 20)), "POS 411111 AMAZON RETAIL", rng.randint(900, 4200), "debit"))
            txns.append(_txn(tenant.id, on(rng.randint(5, 25)), "UPI-HPCL FUEL-PUMP@sbi", rng.randint(1500, 2400), "debit"))
            if months_back % 3 == 0:
                txns.append(_txn(tenant.id, on(rng.randint(10, 24)), "UPI-APOLLO PHARMACY@ybl", rng.randint(400, 1400), "debit"))

        # one dramatic anomaly last month: 12x typical shopping spend
        last_month = (first_of_month - timedelta(days=1)).replace(day=15)
        txns.append(_txn(tenant.id, last_month, "POS 411111 CROMA ELECTRONICS MACBOOK", 148000, "debit"))

        # current month so far, so the workspace shows live inflow/outflow
        txns.append(_txn(tenant.id, first_of_month, "NEFT-N00231-PIXELWORKS MEDIA SALARY", 125000, "credit"))
        if today.day >= 2:
            txns.append(_txn(tenant.id, first_of_month.replace(day=2), "UPI-NOBROKER RENT PAYMENT-9812@ybl", 32000, "debit"))
        for day in range(2, today.day + 1):
            if day % 3 == 0:
                txns.append(_txn(tenant.id, first_of_month.replace(day=day), "UPI-SWIGGY-ORDER@ybl", rng.randint(180, 720), "debit"))
            if day % 5 == 0:
                txns.append(_txn(tenant.id, first_of_month.replace(day=day), "UPI-BLINKIT-GROCERY@ok", rng.randint(400, 1600), "debit"))

        # dedupe by row_hash (random collisions possible), then insert
        seen: set[str] = set()
        for t in txns:
            if t.row_hash not in seen:
                seen.add(t.row_hash)
                db.add(t)
        db.flush()
        refresh_recurring_flags(db, tenant.id)

        # --- budgets ------------------------------------------------------
        for category, limit in [
            ("food_dining", 6000), ("groceries", 7000), ("shopping", 8000),
            ("transport", 2500), ("fuel", 3000), ("entertainment", 3000),
        ]:
            db.add(Budget(tenant_id=tenant.id, category=category, monthly_limit=Decimal(limit)))

        # --- clients & invoices ------------------------------------------
        clients = [
            Client(tenant_id=tenant.id, name="BrandCraft Agency", email="accounts@brandcraft.in", gstin="29AACCB1234F1Z5"),
            Client(tenant_id=tenant.id, name="Northstar Retail", email="finance@northstar.in", gstin="27AABCN4321G1Z8"),
            Client(tenant_id=tenant.id, name="Kova Health", email="ap@kovahealth.in"),
        ]
        db.add_all(clients)
        db.flush()

        def invoice(client: Client, number: int, issued_days_ago: int, due_in: int,
                    items: list[tuple[str, int, int]], status: str, paid_ratio: float = 0.0) -> Invoice:
            issue = today - timedelta(days=issued_days_ago)
            inv = Invoice(
                tenant_id=tenant.id, client_id=client.id,
                invoice_number=f"INV-{issue.year}-{number:04d}",
                issue_date=issue, due_date=issue + timedelta(days=due_in), status=status,
            )
            subtotal = Decimal("0")
            for description, qty, rate in items:
                line = Decimal(qty) * Decimal(rate)
                subtotal += line
                inv.items.append(InvoiceItem(description=description, quantity=Decimal(qty),
                                             unit_price=Decimal(rate), tax_rate=Decimal("18"), line_total=line))
            inv.subtotal = subtotal
            inv.tax_amount = (subtotal * Decimal("0.18")).quantize(Decimal("0.01"))
            inv.total = subtotal + inv.tax_amount
            if paid_ratio > 0:
                paid = (inv.total * Decimal(str(paid_ratio))).quantize(Decimal("0.01"))
                inv.amount_paid = paid
                inv.payments.append(InvoicePayment(tenant_id=tenant.id, amount=paid,
                                                   paid_at=issue + timedelta(days=10), method="bank_transfer"))
            return inv

        db.add_all([
            invoice(clients[0], 1, 75, 30, [("Brand identity refresh", 1, 85000)], "paid", 1.0),
            invoice(clients[1], 2, 55, 30, [("E-commerce UX audit", 1, 45000), ("Design system tokens", 1, 30000)], "paid", 1.0),
            invoice(clients[0], 3, 40, 30, [("Campaign landing pages", 3, 22000)], "overdue", 0.5),
            invoice(clients[2], 4, 32, 21, [("Patient portal wireframes", 1, 52000)], "overdue"),
            invoice(clients[1], 5, 8, 30, [("Festive campaign creatives", 1, 64000)], "sent"),
            invoice(clients[2], 6, 2, 30, [("Design retainer — this month", 1, 40000)], "draft"),
        ])

        # --- loans --------------------------------------------------------
        db.add_all([
            Loan(tenant_id=tenant.id, name="Car loan", loan_type="car", lender="HDFC Bank",
                 principal=Decimal("650000"), annual_rate=Decimal("9.25"), tenure_months=60,
                 start_date=today - timedelta(days=550)),
            Loan(tenant_id=tenant.id, name="MacBook upgrade", loan_type="personal", lender="Bajaj Finserv",
                 principal=Decimal("180000"), annual_rate=Decimal("13.5"), tenure_months=18,
                 start_date=today - timedelta(days=120)),
        ])

        # --- savings goals ------------------------------------------------
        def goal(name, category, target, months, saved_ratio, started_days_ago):
            g = SavingsGoal(
                tenant_id=tenant.id, name=name, category=category, target_amount=Decimal(target),
                target_date=today + timedelta(days=months * 30),
            )
            g.created_at = datetime.now(timezone.utc) - timedelta(days=started_days_ago)
            saved = Decimal(str(round(target * saved_ratio)))
            if saved > 0:
                # a few contributions over the elapsed period
                n = 3
                per = (saved / n).quantize(Decimal("0.01"))
                for i in range(n):
                    g.contributions.append(GoalContribution(
                        tenant_id=tenant.id, amount=per, note="Monthly transfer",
                        contributed_on=today - timedelta(days=started_days_ago - i * 20),
                    ))
            return g

        db.add_all([
            goal("Emergency fund", "emergency", 600000, 12, 0.55, 180),
            goal("Goa trip", "travel", 80000, 5, 0.20, 60),
            goal("New camera", "gadget", 120000, 8, 0.05, 40),
        ])

        # --- portfolio + 180 days of prices ------------------------------
        portfolio = Portfolio(tenant_id=tenant.id, name="Core portfolio")
        db.add(portfolio)
        db.flush()

        universe = [
            ("RELIANCE", "Reliance Industries", "equity", "Energy", 40, 2450, 0.018),
            ("INFY", "Infosys", "equity", "IT", 120, 1480, 0.016),
            ("TCS", "Tata Consultancy Services", "equity", "IT", 25, 3600, 0.014),
            ("NIFTYBEES", "Nippon NIFTY 50 ETF", "etf", "Index", 900, 240, 0.011),
            ("GOLDBEES", "Nippon Gold ETF", "gold", "Commodity", 1200, 55, 0.008),
            ("LIQUIDBEES", "Liquid ETF", "cash", "Money market", 300, 1000, 0.0004),
        ]
        price_state = {symbol: float(price) for symbol, _, _, _, _, price, _ in universe}
        price_state["NIFTY50"] = 22000.0
        drifts = {symbol: vol for symbol, _, _, _, _, _, vol in universe}
        drifts["NIFTY50"] = 0.010

        for days_back in range(180, 0, -1):
            d = today - timedelta(days=days_back)
            if d.weekday() >= 5:
                continue
            market_shock = rng.gauss(0.0006, 0.009)
            for symbol, vol in drifts.items():
                idio = rng.gauss(0.0002, vol)
                beta = 0.0 if symbol in ("GOLDBEES", "LIQUIDBEES") else 1.0
                price_state[symbol] *= 1 + beta * market_shock + idio
                db.add(AssetPrice(symbol=symbol, price_date=d,
                                  close=Decimal(str(round(price_state[symbol], 4)))))

        for symbol, name, asset_class, sector, qty, buy_price, _vol in universe:
            db.add(Holding(
                tenant_id=tenant.id, portfolio_id=portfolio.id, symbol=symbol, name=name,
                asset_class=asset_class, sector=sector, quantity=Decimal(qty),
                avg_buy_price=Decimal(buy_price),
                current_price=Decimal(str(round(price_state[symbol], 2))),
            ))
        db.flush()

        # --- fire the event chain so health + insights are ready ---------
        bus.publish(db, DomainEvent(name="transactions.imported", tenant_id=tenant.id,
                                    user_id=owner.id, payload={"seed": True, "imported": len(seen)}))
        db.commit()
        logger.info("demo workspace seeded: %s / %s", DEMO_EMAIL, DEMO_PASSWORD)
    finally:
        db.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    seed_demo()
