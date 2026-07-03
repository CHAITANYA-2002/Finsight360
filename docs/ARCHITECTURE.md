# FinSight 360 — Architecture

## System overview

```mermaid
flowchart TB
    subgraph Client
        WEB[React 18 SPA<br/>Vite · Tailwind · TanStack Query]
    end
    subgraph API["FastAPI (backend/app)"]
        MW[Middleware<br/>rate limit · security headers · CORS]
        ROUTES[API v1 routers<br/>thin, no business logic]
        SVC[Business services<br/>expenses · invoicing · lending · investing]
        ENG[Platform engines<br/>health · insights · dashboard · search]
        BUS[(Domain event bus<br/>in-process, transport-agnostic)]
    end
    subgraph Data
        PG[(PostgreSQL 16<br/>SQLite in dev)]
        RD[(Redis<br/>in-process fallback)]
    end
    subgraph ML["ml/ (offline)"]
        TRAIN[Training pipelines<br/>scikit-learn]
        ART[JSON artifacts<br/>pure-Python inference]
    end

    WEB -->|/api/v1 · JWT| MW --> ROUTES --> SVC
    SVC --> PG
    SVC -->|publish| BUS
    BUS -->|recalc / insights / notify / audit| ENG --> PG
    MW --> RD
    TRAIN --> ART --> SVC
```

**Layering rule:** routers validate and delegate; services own business logic,
tenant scoping, audit writes, and event publication; models store facts, not
derivations (EMI, outstanding principal, and totals are always computed).

## The event graph

Modules never call each other's write paths directly — they publish events.

| Event | Published by | Consumed by |
|---|---|---|
| `transactions.imported` | import service | health recalc, insight refresh, notification |
| `invoice.sent` / `invoice.partially_paid` / `invoice.paid` | invoice service | health recalc, insight refresh, notification (paid) |
| `loan.created` / `loan.closed` | loans API | health recalc, insight refresh |
| `holding.changed` | investments API | health recalc, insight refresh |
| `budget.changed` | budgets API | health recalc, insight refresh |
| `user.registered` | auth service | initial health snapshot + insights |

Subscriber failures are logged and swallowed — a broken analyzer can never
abort an invoice payment. Handlers run synchronously in the request's session
so derived state is consistent when the response returns; the `EventBus`
interface is deliberately transport-agnostic for a later Redis/queue swap.

## Entity–relationship model

```mermaid
erDiagram
    TENANTS ||--o{ USERS : has
    TENANTS ||--o{ TRANSACTIONS : owns
    TENANTS ||--o{ IMPORT_BATCHES : owns
    TENANTS ||--o{ BUDGETS : owns
    TENANTS ||--o{ CLIENTS : owns
    TENANTS ||--o{ INVOICES : owns
    TENANTS ||--o{ LOANS : owns
    TENANTS ||--o{ PORTFOLIOS : owns
    TENANTS ||--o{ HEALTH_SCORES : tracks
    TENANTS ||--o{ INSIGHTS : receives
    TENANTS ||--o{ NOTIFICATIONS : receives
    TENANTS ||--o{ AUDIT_LOGS : records
    IMPORT_BATCHES ||--o{ TRANSACTIONS : produced
    CLIENTS ||--o{ INVOICES : billed
    INVOICES ||--o{ INVOICE_ITEMS : contains
    INVOICES ||--o{ INVOICE_PAYMENTS : receives
    PORTFOLIOS ||--o{ HOLDINGS : contains
    HOLDINGS }o--|| ASSET_PRICES : "priced by symbol"
```

Key constraints (see `backend/app/models/`):

- `transactions (tenant_id, row_hash)` unique — row-level import dedup
- `import_batches (tenant_id, content_hash)` unique — file-level dedup
- `invoices (tenant_id, invoice_number)` unique — sequential `INV-YYYY-NNNN`
- `budgets (tenant_id, category)` unique — one budget per category
- `asset_prices (symbol, price_date)` unique — one close per day
- All monetary columns `NUMERIC(14,2)`, quantized in services

## Invoice lifecycle (enforced state machine)

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> sent : send
    draft --> cancelled : cancel
    sent --> partially_paid : payment < balance
    sent --> paid : payment = balance
    sent --> cancelled : cancel (only if ₹0 received)
    sent --> overdue : due date passes (derived)
    partially_paid --> paid : final payment
    partially_paid --> overdue : due date passes (derived)
    paid --> [*]
    cancelled --> [*]
```

Rules enforced in `invoice_service` (all covered by tests):
- only **draft** invoices are editable; **paid**/**cancelled** are immutable
- overpayment is rejected with the exact balance in the error
- cancel is blocked once any money is received
- `overdue` is a stored *view-state*; transition checks resolve it to its
  underlying money state

## Financial health & insight engines

Eight-pillar weighted scorecard (weights in `health_service.WEIGHTS`, Σ=1.0);
each pillar returns `(score, human detail)` so the UI can explain every point.
Insight analyzers (`insight_service.ANALYZERS`) run on every state-changing
event and upsert by `dedupe_key` so re-runs never spam the feed. Both engines
write audit entries naming their trigger.

## Multi-tenancy & RBAC

- Every business row carries `tenant_id`; services scope every query.
- Cross-tenant access returns **404** (existence is not leaked).
- Roles, most→least privileged: `owner, admin, accountant, advisor, member,
  viewer`. `require_role(min)` allows the role and everything above it.
  Writers: expenses/loans/investments need `member+`, invoicing needs
  `accountant+`, user management `admin+`, audit read `admin+`.

## Dual-mode infrastructure

| Concern | Production (Docker) | Local dev fallback |
|---|---|---|
| Database | PostgreSQL 16 | SQLite (same SQLAlchemy models) |
| Rate limiting | Redis fixed-window | in-process counter |
| Config | environment variables | `.env` + safe defaults |

The fallbacks are first-class code paths (tested in CI on both engines), not
hacks — chosen so the platform demos anywhere with zero services.

## Deliberate V1 boundaries

See [ROADMAP.md](ROADMAP.md#deliberately-deferred-post-v1-📋) — schema
bootstraps via metadata (Alembic chain starts at first post-release change),
events are in-process, bank feeds are CSV-first, PDF/email ship as
print-ready HTML and templates.
