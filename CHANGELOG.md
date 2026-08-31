# Changelog

All notable changes to FinSight 360 are documented here.
Format: [Keep a Changelog](https://keepachangelog.com) · Versioning: [SemVer](https://semver.org).

## [1.1.1] — 2026-08-31

Hardening and test-coverage release. No behaviour changes to any feature.

### Security
- **A production deployment can no longer boot on the placeholder JWT signing
  key.** `SECRET_KEY` defaults to `change-me-in-production` so local development
  needs no configuration, but that value is public in this repository, which
  means every token it signs is forgeable by anyone. Docker Compose already
  refused to start without `SECRET_KEY`; a bare
  `ENVIRONMENT=production uvicorn app.main:app` did not. Settings now reject the
  placeholder outright when `ENVIRONMENT=production`, with an error naming the
  variable and how to generate one.

### Added
- **Frontend test suite (48 tests, Vitest + Testing Library).** The web app had
  none; CI only typechecked and built it. Covers token storage, the
  bearer-header interceptor, the 401 refresh-and-retry flow — including that a
  burst of parallel failures triggers exactly one refresh, and that a 401 on the
  login page does not redirect and wipe the error message — FastAPI validation
  error flattening, `en-IN` currency and percentage formatting, category chips,
  and the auth context's mount, login, register and logout paths.
- 13 backend tests for settings validation and CORS parsing (**73 backend
  total**, 121 across both suites).
- CI now runs `npm test` before the frontend build.

### Fixed
- The README test badge counted only the backend suite.

## [1.1.0] — 2026-07-04

Self-tracker release — the platform no longer requires a bank CSV to be useful.

### Added
- **Manual transactions**: add an expense or income by hand (auto-categorized),
  fully edit any field, and delete mistaken entries. Same event chain as
  imports — health score, insights, and recurring detection all refresh.
- **CSV export**: download your transactions (respecting active filters).
- **Savings Goals**: set a target with an optional deadline, log contributions,
  and see honest pace tracking — on-track vs behind-schedule with the exact
  monthly amount needed to catch up. Achieving a goal fires a celebration
  notification; falling behind raises an AI insight. Dashboard goal widget +
  dedicated Goals page.
- 15 new backend tests (60 total) covering manual CRUD, export, dedup safety
  for identical manual entries, and goal lifecycle/pace/isolation.

### Design
- Premium split-screen login, grouped sidebar nav + mobile drawer, toast
  feedback on every action, loading skeletons, richer stat cards, themed
  charts, code-split bundle. (Shipped alongside this release.)

## [1.0.0] — 2026-07-03

First release: the connected financial operating system.

### Added
- **Platform core**: multi-tenant data model (16 tables), JWT auth with
  access/refresh separation, 6-role RBAC, domain event bus, audit logging,
  rate limiting, security headers, structured logging, dual-mode
  persistence (PostgreSQL / SQLite) and cache (Redis / in-process).
- **Expense Intelligence**: multi-bank CSV import (HDFC, ICICI, SBI, Axis,
  generic) with file- and row-level duplicate prevention, merchant
  recognition for UPI/NEFT/IMPS/POS/ACH narrations, ML + rule
  categorization with user override, budgets with pace tracking, recurring
  & subscription detection, robust z-score anomaly detection, Holt
  cashflow forecasting.
- **Invoices & Receivables**: clients, GST line items, enforced lifecycle
  state machine, payment recording with overpayment rejection, immutable
  paid invoices, receivables aging, reminder templates.
- **Loan & Credit Center**: reducing-balance EMI engine, amortization
  schedules, FOIR affordability verdicts, refinancing simulation with
  break-even, debt overview.
- **Investment Center**: portfolios/holdings, allocation, HHI
  diversification score, volatility/Sharpe/beta/VaR from price history,
  rebalancing suggestions.
- **Financial Health Engine**: 8-pillar explainable 0–100 score,
  recalculated on every business event, persisted history.
- **AI Insight Engine**: seven analyzers emitting explained, deduplicated,
  dismissible insights.
- **Executive Workspace** (React 18 + TS + Tailwind): health ring, cashflow
  chart, upcoming obligations, insights, activity, dark mode, global
  search, Ctrl-K command palette, full module pages.
- **ML pipelines**: reproducible categorizer training (seed-locked, JSON
  artifact, pure-Python inference), evaluation metrics, five model cards.
- **DevOps**: Docker Compose (Postgres + Redis + API + nginx SPA),
  health checks, GitHub Actions CI (lint, SQLite + PostgreSQL test runs,
  frontend build, ML reproducibility gate).
- **Docs**: architecture with ER/event/state diagrams, API guide, security
  guide with threat model, deployment guide, developer guide, roadmap.
- Deterministic demo workspace (`demo@finsight360.in` / `demo1234`).

### Verified
- 45 API-level tests green on SQLite and PostgreSQL.
- Frontend production build type-clean.
- ML artifact reproducibility enforced in CI.
