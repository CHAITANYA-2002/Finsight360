# FinSight 360 — API Guide

Interactive documentation (OpenAPI/Swagger) is served at **`/docs`** when the
API is running; the raw schema at `/openapi.json`. This guide covers
conventions and the endpoint map.

Base path: **`/api/v1`** · Auth: **`Authorization: Bearer <access_token>`**

## Conventions

- **Money** is serialized as decimal strings (`"76700.00"`) — parse with a
  decimal type, never float.
- **Errors** are `{"detail": "human-readable message"}` (or a Pydantic
  validation array on 422). Business-rule violations use **409**.
- **Tenancy**: every request is scoped to the caller's workspace; foreign
  IDs return **404**.
- **Rate limits**: 120 req/min per client IP (auth endpoints bucketed
  separately) → **429**.

## Auth

| Method & path | Role | Notes |
|---|---|---|
| `POST /auth/register` | — | Creates workspace + owner, returns token pair |
| `POST /auth/login` | — | Uniform-timing credential check |
| `POST /auth/refresh` | — | Refresh token → new pair |
| `GET /auth/me` · `PATCH /auth/me` | any | Profile, monthly income |
| `POST /auth/users` · `GET /auth/users` | admin | Invite / list workspace members |

Access tokens carry `tenant_id` and `role` claims and expire in 30 min;
refresh tokens (14 d) have a distinct `type` claim and are rejected on access
endpoints.

## Expenses

| Endpoint | Notes |
|---|---|
| `GET /transactions` | Filters: `category, txn_type, search, date_from, date_to, limit, offset` |
| `POST /transactions` | **Manually add** an expense/income; auto-categorizes if no category given |
| `PUT /transactions/{id}` | **Full edit** — amount, date, description, merchant, type, category |
| `DELETE /transactions/{id}` | **Delete** a mistaken/duplicate entry |
| `GET /transactions/export` | **Download CSV** of transactions (honors category/type/date filters) |
| `POST /transactions/import` | multipart CSV; detects HDFC/ICICI/SBI/Axis/generic; 409 on duplicate file |
| `GET /transactions/imports` | Import batch history with dedup counts |
| `PATCH /transactions/{id}` | Recategorize only (marks `category_source=user`) |
| `GET /transactions/cashflow?months=` | Monthly inflow/outflow/net |
| `GET /transactions/forecast?horizon=` | Holt forecast with 80% band; empty if <4 months history |
| `GET /transactions/anomalies` | Robust z-score outliers with explanations |
| `GET /transactions/recurring` | Recurring groups + subscription flags |
| `GET /transactions/spending?month=YYYY-MM` | Category totals |
| `GET/PUT /budgets` · `DELETE /budgets/{id}` | Budget upsert returns live status |

## Invoicing

| Endpoint | Notes |
|---|---|
| `GET/POST /clients` · `PUT /clients/{id}` | Duplicate names rejected (409) |
| `GET/POST /invoices` · `GET/PUT /invoices/{id}` | PUT only while draft |
| `POST /invoices/{id}/send` | draft → sent |
| `POST /invoices/{id}/payments` | Overpayment → 422; full payment fires `invoice.paid` |
| `POST /invoices/{id}/cancel` | Blocked once money received |
| `GET /invoices/receivables` | Outstanding, overdue, aging buckets |
| `GET /invoices/{id}/reminder?tone=polite|firm` | Email template |

## Loans

| Endpoint | Notes |
|---|---|
| `GET/POST /loans` · `POST /loans/{id}/close` | Views include EMI, outstanding, progress |
| `GET /loans/{id}/schedule` | Full amortization table |
| `GET /loans/overview` | Total EMIs, FOIR, weighted rate, debt health |
| `POST /loans/affordability` | FOIR verdict: comfortable / stretched / unaffordable + explanation |
| `POST /loans/refinance` | New-rate simulation, net saving after fee, break-even months |

## Investments

| Endpoint | Notes |
|---|---|
| `GET/POST /investments/portfolios` | With holdings |
| `POST /investments/portfolios/{id}/holdings` · `DELETE /investments/holdings/{id}` | Fires `holding.changed` |
| `GET /investments/overview` | Value, P&L, allocation, diversification, concentration flag |
| `GET /investments/risk` | Volatility, Sharpe, beta, VaR — `null` + `data_note` when history is insufficient |
| `GET /investments/rebalance` | Target-allocation drift suggestions |

## Savings Goals

| Endpoint | Notes |
|---|---|
| `GET /goals` | Goals with computed progress, pace, and monthly-needed |
| `POST /goals` | Create a goal (name, category, target_amount, optional target_date) |
| `DELETE /goals/{id}` | Delete a goal and its contributions |
| `POST /goals/{id}/contributions` | Add a contribution; returns updated goal, fires achievement notification |
| `GET /goals/{id}/contributions` | Contribution history |

## Platform

| Endpoint | Notes |
|---|---|
| `GET /dashboard` | The complete executive-workspace payload |
| `GET /health-score` · `POST /health-score/recompute` · `GET /health-score/history` | 8-pillar breakdown with details |
| `GET /insights` · `POST /insights/refresh` · `POST /insights/{id}/dismiss` | Severity-ordered, explained insights |
| `GET /notifications` · `POST /notifications/read` | Optional `notification_id` to mark one |
| `GET /search?q=` | Global: transactions, clients, invoices, loans, holdings |
| `GET /audit?limit=` | admin+ · full audit trail |
| `GET /healthz` (no `/api/v1` prefix) | Liveness for orchestrators |

## Example: the connected flow

```bash
TOKEN=$(curl -s localhost:8000/api/v1/auth/login \
  -H 'content-type: application/json' \
  -d '{"email":"demo@finsight360.in","password":"demo1234"}' | jq -r .access_token)

# record a payment…
curl -s -X POST localhost:8000/api/v1/invoices/5/payments \
  -H "authorization: Bearer $TOKEN" -H 'content-type: application/json' \
  -d '{"amount":"75520.00","paid_at":"2026-07-03","method":"upi"}'

# …and watch the platform react
curl -s localhost:8000/api/v1/audit -H "authorization: Bearer $TOKEN" \
  | jq '.[0:4] | .[].action'
# "insights.generated"  "health.recalculated"  "invoice.payment_recorded" ...
```
