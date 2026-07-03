<div align="center">

# FinSight 360

**AI-powered financial operating system for individuals, freelancers, and small businesses**

[![CI](https://github.com/CHAITANYA-2002/finsight360/actions/workflows/ci.yml/badge.svg)](https://github.com/CHAITANYA-2002/finsight360/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11-blue)
![React](https://img.shields.io/badge/react-18-61dafb)
![License](https://img.shields.io/badge/license-MIT-green)

*Not an expense tracker. Not an invoice app. One connected financial system where
every module feeds every other module.*

</div>

---

## What it does

| Module | What you get |
|---|---|
| **Executive Workspace** | Health score, net worth, cashflow, upcoming bills/EMIs, receivables, AI insights, activity — one screen. Global search + `Ctrl K` command palette. |
| **Expense Intelligence** | **Manual add / edit / delete** of any expense or income, **CSV import** for **HDFC / ICICI / SBI / Axis / generic** formats, **CSV export** of your data, merchant recognition for UPI/NEFT/POS/ACH narrations, ML + rule categorization, budgets with pace tracking, recurring & subscription detection, anomaly detection, cashflow forecasting. |
| **Savings Goals** | Set a target (emergency fund, a trip, a gadget) with an optional deadline, log contributions, and get honest pace tracking — on-track vs behind-schedule with the exact monthly amount needed to catch up. Falling behind raises an AI insight; hitting the target fires a celebration. |
| **Invoices & Receivables** | Clients, GST line items, a **lifecycle state machine** (draft → sent → partially_paid → paid / overdue / cancelled), payment recording, aging buckets, reminder templates. Paid invoices are immutable. |
| **Loan & Credit Center** | Reducing-balance EMI engine, amortization schedules, **FOIR affordability verdicts**, refinancing simulation with break-even analysis, debt health. |
| **Investment Center** | Portfolios & holdings, allocation, HHI diversification score, **volatility / Sharpe / beta / VaR** from stored price history, rebalancing suggestions. |
| **Financial Health Engine** | One 0–100 score from 8 weighted pillars — every point explainable, recalculated on every business event, tracked over time. |
| **AI Insight Engine** | Not a chatbot: analyzers that emit *explained* insights — spending anomalies, projected liquidity shortfalls, FOIR warnings, subscription waste, collection risk, portfolio concentration & drift. Every insight says **why** and **what to do**. |

Built for two ways of working: **import a bank statement** and let the engine
categorize everything, or **track by hand** — add each expense as it happens,
edit or delete freely, and set savings goals. Either way, every change flows
into the same financial engine.

## The connected-events architecture

The platform behaves like one organism. Record an invoice payment and:

```
invoice.paid
  → cashflow updated            (receivables, dashboard)
  → financial health recalculated  (snapshot persisted)
  → AI insights refreshed        (collection risk cleared?)
  → notification created         ("Invoice INV-2026-0042 fully paid")
  → audit log written            (who, what, when, trigger)
```

Handlers are isolated — a failing subscriber logs and never aborts the business
operation. The bus interface is transport-agnostic (in-process today, Redis
pub/sub when scale demands it).

## Quick start

### One command (Docker)

```bash
cp .env.example .env       # set SECRET_KEY + POSTGRES_PASSWORD
docker compose up --build
```

→ Web app at **http://localhost:3000**, API docs at **http://localhost:8000/docs**.
A demo workspace is seeded automatically: **demo@finsight360.in / demo1234**.

### Zero-dependency local dev (no Docker, no Postgres, no Redis)

```bash
# API — SQLite + in-process cache fallbacks kick in automatically
cd backend
python -m venv .venv && .venv/Scripts/activate   # or source .venv/bin/activate
pip install -r requirements-dev.txt
python -m app.seed.demo                          # optional demo data
uvicorn app.main:app --port 8001

# Web
cd ../frontend
npm install && npm run dev                       # http://localhost:5173
```

### Tests

```bash
cd backend && pytest        # 45 tests: lifecycle rules, EMI math, RBAC, event chain, tenant isolation
```

## Engineering highlights

- **Money is `Decimal`** (`NUMERIC(14,2)`) end to end — no float in any financial path.
- **Multi-tenant + RBAC**: every business row carries `tenant_id`; six roles
  (owner → viewer) enforced at the dependency layer; cross-tenant reads return
  404, never leaking existence.
- **Business rules enforced in one place**: invoice transitions, overpayment
  rejection, duplicate-import prevention (file-level SHA-256 **and**
  row-level content hashing), draft-only editing.
- **Explainable ML with honest fallbacks**: models export to JSON (pure-Python
  inference, no pickle drift), abstain below confidence thresholds, and every
  model ships a [model card](ml/model_cards/) documenting limitations.
- **Security**: JWT access/refresh with type-guarded claims, bcrypt, rate
  limiting (Redis or in-process), security headers, uniform-timing login,
  audit logging on every critical mutation.
- **CI proves reproducibility**: the ML job retrains the categorizer and fails
  if the committed artifact differs.

## Documentation

| Doc | Contents |
|---|---|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | System design, ER diagram, event graph, business rules |
| [docs/API.md](docs/API.md) | REST API guide (also live at `/docs`) |
| [docs/SECURITY.md](docs/SECURITY.md) | Threat model and controls |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Docker, environment, production notes |
| [docs/DEVELOPER_GUIDE.md](docs/DEVELOPER_GUIDE.md) | Codebase tour, conventions, how to add a module |
| [docs/ROADMAP.md](docs/ROADMAP.md) | What shipped, what's deferred and why |
| [ml/model_cards/](ml/model_cards/) | Per-model cards: method, metrics, limitations |

## Stack

FastAPI · SQLAlchemy 2.0 · PostgreSQL / SQLite · Redis (optional) · React 18 ·
TypeScript · Vite · Tailwind · TanStack Query · Recharts · scikit-learn (training only) ·
Docker Compose · GitHub Actions

## License

[MIT](LICENSE)
