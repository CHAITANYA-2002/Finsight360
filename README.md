<div align="center">

<img src="docs/assets/hero.svg" alt="FinSight 360 — AI-Powered Financial Operating System" width="100%" />

<h1>FinSight 360</h1>

**One connected financial operating system for individuals, freelancers, and small businesses.**
*Track expenses, raise invoices, plan loans, grow investments, and hit savings goals — with an AI layer that explains every recommendation.*

<p>
<a href="https://github.com/CHAITANYA-2002/Finsight360/actions/workflows/ci.yml"><img src="https://github.com/CHAITANYA-2002/Finsight360/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
<img src="https://img.shields.io/badge/backend-FastAPI%20%C2%B7%20SQLAlchemy%202.0-009688" alt="backend">
<img src="https://img.shields.io/badge/frontend-React%2018%20%C2%B7%20TypeScript%20%C2%B7%20Vite-3b66f5" alt="frontend">
<img src="https://img.shields.io/badge/tests-121%20passing-3ddc97" alt="tests">
<img src="https://img.shields.io/badge/license-MIT-555" alt="license">
</p>

</div>

---

## ✨ At a glance

<div align="center">
<img src="docs/screenshots/dashboard.png" alt="Executive workspace" width="90%" />
<br/><em>The Executive Workspace — health score, net worth, cashflow, upcoming bills, AI insights and savings goals on one screen.</em>
</div>

<br/>

<table>
<tr>
<td width="50%"><img src="docs/screenshots/goals.png" alt="Savings goals" /><p align="center"><em>Savings Goals with honest pace tracking</em></p></td>
<td width="50%"><img src="docs/screenshots/investments.png" alt="Investments" /><p align="center"><em>Investment Center — Sharpe, beta, VaR from real price history</em></p></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/expenses.png" alt="Expenses" /><p align="center"><em>Expense Intelligence — add by hand or import a bank CSV</em></p></td>
<td width="50%"><img src="docs/screenshots/invoices.png" alt="Invoices" /><p align="center"><em>Invoices &amp; Receivables with an enforced lifecycle</em></p></td>
</tr>
</table>

---

## Why it's different

This is **not** an expense tracker with an invoice tab bolted on. Every module is
wired into a single **domain event graph**, so the platform behaves like one
organism. Record an invoice payment and watch it ripple:

```
invoice.paid
  → cashflow updated            (receivables, dashboard)
  → financial health recalculated  (snapshot persisted to history)
  → AI insights refreshed        (collection risk cleared)
  → notification created         ("Invoice INV-2026-0042 fully paid")
  → audit log written            (who · what · when · trigger)
```

The same chain fires when you import transactions, add a loan, change a holding,
or contribute to a goal. Nothing is a dead end.

---

## Modules

| Module | What you get |
|---|---|
| 🏠 **Executive Workspace** | Health score, net worth, cashflow chart, upcoming bills/EMIs, receivables, AI insights, savings goals, recent activity — plus global search & a `⌘K` command palette. |
| 🧾 **Expense Intelligence** | **Add / edit / delete** transactions by hand **or** import **HDFC / ICICI / SBI / Axis / generic** bank CSVs. Merchant recognition, ML + rule categorization, budgets, recurring & subscription detection, anomaly detection, cashflow forecasting, and **CSV export**. |
| 📄 **Invoices & Receivables** | Clients, GST line items, an enforced lifecycle (draft → sent → partially paid → paid / overdue / cancelled), payment recording, aging buckets, reminder templates. Paid invoices are immutable. |
| 💳 **Loan & Credit Center** | Reducing-balance EMI engine, amortization schedules, **FOIR affordability verdicts**, refinancing simulation with break-even, debt health. |
| 🎯 **Savings Goals** | Targets with optional deadlines, contribution logging, and **honest pace tracking** — on-track vs behind-schedule with the exact monthly amount to catch up. Achieving a goal celebrates; falling behind raises an insight. |
| 📈 **Investment Center** | Portfolios & holdings, allocation, diversification score, and **volatility / Sharpe / beta / VaR** computed from stored price history, with rebalancing suggestions. |
| ❤️ **Financial Health Engine** | One explainable 0–100 score from 8 weighted pillars, recalculated on every event, tracked over time. |
| ✨ **AI Insight Engine** | Not a chatbot — analyzers that emit *explained* insights (anomalies, liquidity shortfalls, FOIR warnings, subscription waste, collection risk, portfolio drift, goals behind pace). Every insight says **why** and **what to do**. |

Built for **two ways of working**: import a bank statement and let the engine
categorize everything, or **track by hand** — add each expense as it happens and
set savings goals. Either way, it all flows into the same engine.

---

## Quick start

### One command (Docker)

```bash
cp .env.example .env       # set SECRET_KEY + POSTGRES_PASSWORD
docker compose up --build
```

→ Web at **http://localhost:3000**, API docs at **http://localhost:8000/docs**.
A demo workspace is seeded: **demo@finsight360.in / demo1234**.

### Zero-dependency local dev (no Docker, no Postgres, no Redis)

```bash
# API — SQLite + in-process cache fallbacks kick in automatically
cd backend
python -m venv .venv && .venv\Scripts\activate     # or: source .venv/bin/activate
pip install -r requirements-dev.txt
python -m app.seed.demo                            # optional demo data
uvicorn app.main:app --port 8000

# Web
cd ../frontend
npm install && npm run dev                         # http://localhost:5173
```

### Tests

**121 tests**, no services required — both suites run against in-memory
fixtures, so a fresh clone can verify itself.

```bash
cd backend  && pytest        # 73 tests
cd frontend && npm test      # 48 tests
```

| Suite | Covers |
|---|---|
| `backend/tests` | Invoice lifecycle rules, EMI amortisation, RBAC, the domain event chain, goal pacing, tenant isolation, and the settings guard that refuses to boot production on the placeholder signing key. |
| `frontend/src/**/*.test.ts(x)` | Token storage, the bearer-header interceptor, the 401 refresh-and-retry flow (including that it only refreshes once for a burst of parallel failures), FastAPI error flattening, `en-IN` currency and percentage formatting, category chips, and the auth context's mount, login, register and logout paths. |

CI additionally re-runs the backend suite against **PostgreSQL**, and retrains
the categoriser to prove the committed artifact is reproducible.

---

## Engineering highlights

- **Money is `Decimal`** (`NUMERIC(14,2)`) end-to-end — no float in any financial path.
- **Multi-tenant + RBAC** — every business row carries `tenant_id`; six roles (owner → viewer); cross-tenant reads return 404, never leaking existence.
- **Business rules in one place** — invoice transitions, overpayment rejection, duplicate-import prevention (file-level SHA-256 **and** row-level hashing), dedup-safe manual entries.
- **Explainable ML with honest fallbacks** — models export to JSON (pure-Python inference, no pickle drift), abstain below confidence thresholds, and each ships a [model card](ml/model_cards/).
- **Security** — JWT access/refresh with type-guarded claims, bcrypt, rate limiting, security headers, uniform-timing login, audit logging on every mutation.
- **Runs two ways from one codebase** — PostgreSQL + Redis in Docker, or SQLite + in-process cache locally. CI tests **both**.

---

## Architecture

```mermaid
flowchart LR
    WEB[React 18 SPA] -->|/api · JWT| API[FastAPI]
    API --> SVC[Business services]
    SVC --> DB[(PostgreSQL / SQLite)]
    SVC -->|publish| BUS[(Domain event bus)]
    BUS --> ENG[Health · Insights · Notifications · Audit]
    ENG --> DB
    ML[JSON model artifacts] --> SVC
```

Full design, ER diagram, event graph and business rules in
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

| Doc | Contents |
|---|---|
| [ARCHITECTURE](docs/ARCHITECTURE.md) | System design, ER & event diagrams, business rules |
| [API](docs/API.md) | REST guide (also live at `/docs`) |
| [SECURITY](docs/SECURITY.md) | Threat model & controls |
| [DEPLOYMENT](docs/DEPLOYMENT.md) | Docker, environment, production notes |
| [DEVELOPER GUIDE](docs/DEVELOPER_GUIDE.md) | Codebase tour & conventions |
| [ROADMAP](docs/ROADMAP.md) | What shipped, what's deferred and why |
| [model cards](ml/model_cards/) | Per-model method, metrics, limitations |

---

## Tech stack

**Backend** FastAPI · SQLAlchemy 2.0 · PostgreSQL / SQLite · Redis · PyJWT · bcrypt
**Frontend** React 18 · TypeScript · Vite · Tailwind · TanStack Query · Recharts
**ML** scikit-learn (training only → JSON artifacts) **DevOps** Docker Compose · GitHub Actions

---

<div align="center">

Built to feel like **Version 1 of a real fintech product** — not a tutorial.

<sub>MIT licensed · Demo data only, no secrets committed</sub>

</div>
