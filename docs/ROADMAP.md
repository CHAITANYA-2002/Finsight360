# FinSight 360 — Implementation Roadmap

> Status legend: ✅ shipped · 🚧 in progress · 📋 planned

This document is the engineering source of truth for what exists, what is being
built, and what is deliberately deferred. It is kept honest: nothing is marked
✅ unless it builds and its tests pass.

---

## Guiding constraints

1. **One connected system.** Every module publishes and consumes domain events.
   No module ships until it participates in the event graph
   (`transaction.imported`, `invoice.paid`, `loan.created`, … →
   financial-health recalculation → insight generation → notification → audit).
2. **Runs two ways.** `docker compose up` (PostgreSQL + Redis + API + web) *and*
   zero-dependency local dev (SQLite + in-memory cache). Same codebase, same
   behavior, environment-selected via `DATABASE_URL` / `REDIS_URL`.
3. **Money is `Decimal`.** All monetary columns are `NUMERIC(14,2)`. Floats are
   forbidden in business logic.
4. **Explainable ML.** Every model has a training script, evaluation metrics, a
   model card, and a deterministic rule-based fallback so the platform degrades
   gracefully when artifacts are absent.
5. **Tenant isolation everywhere.** Every business row carries `tenant_id`;
   query scoping is enforced in the service layer, never left to the route.

---

## Phase 0 — Foundation ✅

- Monorepo scaffold (`backend/`, `frontend/`, `ml/`, `docs/`)
- FastAPI application factory, settings via `pydantic-settings`, structured
  JSON logging, security headers middleware, rate limiting
- SQLAlchemy 2.0 models + session management (PostgreSQL / SQLite dual mode)
- JWT auth (access + refresh), bcrypt password hashing, RBAC dependencies
- Multi-tenant data model, audit log, in-process domain event bus
- Docker Compose, Dockerfiles, GitHub Actions CI, `.env.example`

## Phase 1 — Expense Intelligence ✅

- CSV import: multi-bank Indian formats (HDFC, ICICI, SBI, Axis, generic),
  header auto-detection, duplicate-import prevention (content hashing)
- Transaction normalization, merchant recognition, auto-categorization
  (ML model + rule fallback)
- Budgets with period tracking and adherence scoring
- Recurring-expense / subscription detection
- Monthly trends, cashflow analysis, anomaly detection

## Phase 2 — Invoices & Receivables ✅

- Clients, invoices, line items, taxes (GST-style), invoice numbering
- Lifecycle state machine: draft → sent → partially_paid → paid / overdue /
  cancelled, with enforced transitions (no edits after payment)
- Payment recording → cashflow events, receivables aging, overdue tracking
- Email reminder templates, audit trail on every mutation

## Phase 3 — Loans & Credit ✅

- EMI engine (reducing-balance amortization), affordability + FOIR
- Loan comparison, refinancing simulation, prepayment scenarios
- Debt overview feeding financial health

## Phase 4 — Investments ✅

- Portfolio + holdings, asset allocation, diversification scoring
- Risk metrics: volatility, Sharpe, beta, historical VaR
- Rebalancing suggestions

## Phase 5 — Financial Health Engine ✅

- Unified 0–100 score from eight weighted pillars: savings rate, cashflow
  stability, debt burden (FOIR), budget adherence, investment diversification,
  recurring-expense load, emergency-fund months, payment behaviour
- Recalculated on every relevant domain event; component-level explanation

## Phase 6 — AI Insight Engine ✅

- Rule + model driven insight generation (anomalies, liquidity risk, debt
  warnings, subscription waste, concentration risk, collection risk,
  budget recommendations) — each with explanation and severity
- Insights persisted, dismissible, surfaced on the workspace

## Phase 7 — Executive Workspace (frontend) ✅

- React 18 + Vite + TypeScript + Tailwind, dark mode, command palette,
  global search, keyboard shortcuts
- Workspace: health score, net worth, cashflow, bills/EMIs, receivables,
  budget status, AI insights, notifications, recent activity, quick actions
- Module pages: Expenses (import wizard), Invoices, Loans, Investments,
  Analytics, Settings

## Phase 8 — ML pipelines & docs ✅

- Training scripts + evaluation + model cards for: expense categorization,
  recurring detection, anomaly detection, cashflow forecasting, health scoring
- Full documentation set (architecture, ER diagram, API, security, deployment,
  developer guide, model docs)

---

## Deliberately deferred (post-V1) 📋

| Item | Why deferred |
|---|---|
| Alembic migration chain | V1 bootstraps schema via metadata; migrations start at first schema change after release |
| Async task queue (Celery/ARQ) | Event volume at V1 does not justify it; bus interface is transport-agnostic |
| Live bank feeds (Account Aggregator) | Requires licensed AA integration; CSV import covers V1 |
| PDF invoice rendering service | HTML print-ready template ships in V1; wkhtmltopdf service later |
| Real email delivery | Templates + outbox pattern in V1; SMTP/SES adapter later |
| Multi-currency | INR-first; currency column exists, conversion engine deferred |
| WebSocket live updates | Polling + event-driven cache invalidation acceptable at V1 scale |

## Known technical risks

1. **Windows dev parity** — mitigated by SQLite/in-memory fallbacks and CI on Linux.
2. **ML artifact drift** — mitigated by versioned artifacts + rule fallbacks.
3. **Event-handler failure cascades** — handlers are isolated; a failing
   subscriber logs and never aborts the triggering transaction.
4. **Float leakage into money math** — mitigated by `Decimal` discipline and
   unit tests asserting types on financial calculations.
