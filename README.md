<div align="center">

<img src="docs/assets/hero.svg" alt="FinSight 360 — AI-Powered Financial Operating System" width="100%" />

<h1>FinSight 360</h1>

**One connected financial operating system for individuals, freelancers, and small businesses.**

*Expenses, invoices, loans, investments and savings goals — wired into a single domain event graph,
with an explainable AI layer that says **why** every number moved.*

<p>
<a href="https://github.com/CHAITANYA-2002/Finsight360/actions/workflows/ci.yml"><img src="https://github.com/CHAITANYA-2002/Finsight360/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
<img src="https://img.shields.io/badge/backend-FastAPI%20%C2%B7%20SQLAlchemy%202.0-009688" alt="backend">
<img src="https://img.shields.io/badge/frontend-React%2018%20%C2%B7%20TypeScript%20%C2%B7%20Vite-3b66f5" alt="frontend">
<img src="https://img.shields.io/badge/tests-121%20passing-3ddc97" alt="tests">
<img src="https://img.shields.io/badge/endpoints-65-bc8cff" alt="endpoints">
<img src="https://img.shields.io/badge/license-MIT-555" alt="license">
</p>

</div>

---

## Contents

| | |
|---|---|
| [At a glance](#at-a-glance) · [The one idea](#the-one-idea-that-shapes-everything) · [Architecture](#architecture) · [Domain model](#domain-model) | [Request lifecycle](#request-lifecycle) · [Modules in depth](#modules-in-depth) · [Health engine](#the-financial-health-engine) |
| [Insight engine](#the-insight-engine) · [Machine learning](#machine-learning) · [API reference](#api-reference) · [Security](#security-model) | [Frontend](#frontend-architecture) · [Testing](#testing) · [Running it](#running-it) · [Deployment & CI](#deployment--ci) |

---

## At a glance

<div align="center">
<img src="docs/screenshots/dashboard.png" alt="Executive Workspace — health score, net worth, cashflow chart, upcoming bills, AI insights and savings goals on one screen" width="92%" />
<br/><em><b>The Executive Workspace</b> — health score, net worth, cashflow, upcoming bills, receivables, AI insights and goals, all on one screen.</em>
</div>

<br/>

<table>
<tr>
<td width="50%"><img src="docs/screenshots/expenses.png" alt="Expense Intelligence page" /><p align="center"><em><b>Expense Intelligence</b><br/>Add by hand or import a bank CSV</em></p></td>
<td width="50%"><img src="docs/screenshots/insights.png" alt="AI Insights page" /><p align="center"><em><b>AI Insights</b><br/>Every card explains itself</em></p></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/invoices.png" alt="Invoices and receivables page" /><p align="center"><em><b>Invoices & Receivables</b><br/>Enforced lifecycle, aging buckets</em></p></td>
<td width="50%"><img src="docs/screenshots/loans.png" alt="Loan and credit centre page" /><p align="center"><em><b>Loan & Credit Center</b><br/>Amortisation, FOIR, refinancing</em></p></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/investments.png" alt="Investment centre page" /><p align="center"><em><b>Investment Center</b><br/>Sharpe, beta and VaR from price history</em></p></td>
<td width="50%"><img src="docs/screenshots/goals.png" alt="Savings goals page" /><p align="center"><em><b>Savings Goals</b><br/>Honest pace tracking, not just a bar</em></p></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/dashboard-dark.png" alt="Dashboard in dark theme" /><p align="center"><em><b>Dark theme</b><br/>Charts re-themed, not inverted</em></p></td>
<td width="50%"><img src="docs/screenshots/login.png" alt="Split-screen login" /><p align="center"><em><b>Split-screen login</b><br/>One-click demo workspace</em></p></td>
</tr>
</table>

> Every screenshot is a real render of the app against the seeded demo workspace
> (`python -m app.seed.demo`) — nine months of generated transactions, invoices,
> loans, holdings and goals. Re-shoot them with `node frontend/scripts/shoot.mjs`.

---

## The one idea that shapes everything

This is **not** an expense tracker with an invoice tab bolted on.

Most personal-finance software is a set of disconnected ledgers: your spending
lives in one screen, your invoices in another, your loans in a third. Nothing
knows about anything else, so nothing can tell you what your money is actually
doing.

FinSight is built the other way round. Every module publishes **domain events**,
and a subscriber graph reacts. Record one invoice payment and watch it ripple:

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant API as InvoiceService
    participant BUS as Domain event bus
    participant H as Health engine
    participant I as Insight engine
    participant N as Notifications
    participant A as Audit log

    U->>API: POST /invoices/42/payments  ₹85,000
    API->>API: validate transition, reject overpayment
    API->>A: audit "invoice.payment_recorded"
    API->>BUS: publish invoice.paid
    BUS->>H: recompute all 8 pillars → snapshot
    H->>A: audit "health.recalculated" (trigger: invoice.paid)
    BUS->>I: re-run 8 analyzers → upsert by dedupe_key
    I->>A: audit "insights.generated"
    Note over I: collection-risk insight for this<br/>invoice disappears on its own
    BUS->>N: "Invoice INV-2026-0042 fully paid"
    API-->>U: 200 — dashboard already consistent
```

The same chain fires when you import transactions, add or close a loan, change a
holding, edit a budget, or contribute to a goal. **Nothing is a dead end.**

Three design constraints make this safe:

- **Handlers run synchronously inside the request's DB session**, so by the time
  the response returns, the health score and insights are already consistent. No
  eventual-consistency window where the dashboard is stale.
- **A failing subscriber can never abort the business operation.** Handler
  exceptions are logged and swallowed — a broken insight analyzer must not stop
  you recording a payment.
- **The bus is transport-agnostic.** It is an in-process `defaultdict` of
  handlers today; swapping in Redis or a queue touches no publisher.

<sup>Source: [`app/core/events.py`](backend/app/core/events.py) · [`app/services/event_wiring.py`](backend/app/services/event_wiring.py)</sup>

---

## Architecture

```mermaid
flowchart TB
    subgraph client["Browser"]
        SPA["React 18 SPA<br/>TypeScript · Vite · Tailwind<br/>TanStack Query · Recharts"]
    end

    subgraph edge["Edge"]
        NGINX["nginx<br/>static assets + /api proxy"]
    end

    subgraph api["FastAPI application"]
        MW["Middleware<br/>rate limit · security headers · timing"]
        DEPS["Dependencies<br/>JWT decode · user load · RBAC"]
        ROUTES["9 routers · 65 endpoints"]
        SVC["17 business services"]
        BUS(["Domain event bus"])
        ENG["Health · Insights<br/>Notifications · Audit"]
    end

    subgraph data["Persistence"]
        PG[("PostgreSQL 16<br/>or SQLite")]
        REDIS[("Redis<br/>or in-process")]
    end

    ML["ml/artifacts/categorizer.json<br/>pure-Python inference"]

    SPA -->|"JSON + Bearer JWT"| NGINX
    NGINX --> MW
    MW --> DEPS --> ROUTES --> SVC
    SVC --> PG
    SVC -->|publish| BUS
    BUS --> ENG
    ENG --> PG
    MW -.->|counters| REDIS
    ML -.->|load once, lru_cache| SVC
```

| Layer | Responsibility | Rule it obeys |
|---|---|---|
| **Routers** (`app/api/v1/`) | HTTP shape, status codes, RBAC dependency | No business logic, no raw SQL |
| **Schemas** (`app/schemas/`) | Pydantic request/response contracts | The only types that cross the HTTP boundary |
| **Services** (`app/services/`) | All business rules and finance math | Take `db: Session`, never touch `Request` |
| **Models** (`app/models/`) | SQLAlchemy 2.0 tables, enums, state maps | Store facts, never derive them |
| **Core** (`app/core/`) | Config, DB, security, events, rate limiting | Knows nothing about any business module |

**Why the layering is strict:** every derived number — outstanding principal,
goal progress, health score — is computed from stored facts on read, never
cached in a column. A denormalised `goal.saved_amount` column would drift the
first time a contribution was deleted. `_saved_amount()` sums the contributions
instead, so it cannot.

---

## Domain model

**19 tables.** Every business row carries `tenant_id`.

```mermaid
erDiagram
    TENANTS ||--o{ USERS : "has"
    TENANTS ||--o{ TRANSACTIONS : ""
    TENANTS ||--o{ INVOICES : ""
    TENANTS ||--o{ LOANS : ""
    TENANTS ||--o{ PORTFOLIOS : ""
    TENANTS ||--o{ SAVINGS_GOALS : ""
    TENANTS ||--o{ HEALTH_SCORES : ""
    TENANTS ||--o{ INSIGHTS : ""

    IMPORT_BATCHES ||--o{ TRANSACTIONS : "sourced"
    BUDGETS }o--|| TENANTS : "per category"

    CLIENTS ||--o{ INVOICES : "billed to"
    INVOICES ||--o{ INVOICE_ITEMS : "GST lines"
    INVOICES ||--o{ INVOICE_PAYMENTS : "settled by"

    PORTFOLIOS ||--o{ HOLDINGS : "contains"
    ASSET_PRICES }o--|| HOLDINGS : "prices by symbol"

    SAVINGS_GOALS ||--o{ GOAL_CONTRIBUTIONS : "funded by"

    NOTIFICATIONS }o--|| TENANTS : ""
    AUDIT_LOGS }o--|| TENANTS : ""
```

<details>
<summary><b>All 19 tables, grouped by module</b></summary>

| Module | Tables | Notable constraints |
|---|---|---|
| **Tenancy** | `tenants`, `users` | `uq_users_email`; 6-level role hierarchy |
| **Expenses** | `import_batches`, `transactions`, `budgets` | `uq_import_tenant_hash` (a file imports once), `uq_txn_tenant_rowhash` (a row imports once), `uq_budget_tenant_category` |
| **Invoicing** | `clients`, `invoices`, `invoice_items`, `invoice_payments` | `uq_invoice_tenant_number`; items and payments cascade-delete |
| **Lending** | `loans` | Stores facts only — EMI, amortisation and FOIR are all derived |
| **Investing** | `portfolios`, `holdings`, `asset_prices` | `uq_price_symbol_date`; benchmark series stored under `NIFTY50` |
| **Goals** | `savings_goals`, `goal_contributions` | Saved amount computed on read, never stored |
| **Platform** | `health_scores`, `insights`, `notifications`, `audit_logs` | `insights.dedupe_key` indexed; health components stored as JSON for explainability |

**Money is `Decimal` everywhere** — `NUMERIC(14,2)` in the database, `Decimal` in
Python, quantised with `ROUND_HALF_UP`. There is no `float` anywhere in a
financial path. Floats appear only in statistics (volatility, z-scores), never
in an amount.

</details>

---

## Request lifecycle

Every authenticated request walks the same path:

```mermaid
flowchart LR
    A["Request"] --> B{"Rate limit<br/>IP + bucket"}
    B -->|over| B429["429"]
    B -->|ok| C{"Bearer token?"}
    C -->|missing| C401["401"]
    C -->|present| D["decode_token<br/>HS256, type=access"]
    D -->|invalid/expired| C401
    D --> E["Load User by sub"]
    E -->|inactive/gone| C401
    E --> F{"require_role<br/>index ≤ minimum"}
    F -->|below| F403["403"]
    F --> G["Service<br/>scoped by user.tenant_id"]
    G --> H["Audit + publish event"]
    H --> I["Response<br/>+ security headers"]
```

Two details that matter more than they look:

- **Auth endpoints get their own rate-limit bucket** (`auth` vs `api`), so a
  credential-stuffing attempt cannot exhaust a legitimate user's API budget.
- **`tenant_id` comes from the freshly-loaded `User` row, never from the JWT
  claim.** The token carries `tenant_id` for convenience, but every query scopes
  on the database value — so moving a user between tenants takes effect
  immediately rather than when their token expires.

---

## Modules in depth

### Expense Intelligence

The import path is entirely content-addressed, which is what makes re-importing
an overlapping statement safe:

```mermaid
flowchart TB
    CSV["Bank CSV"] --> SNIFF["Sniff headers<br/>HDFC · ICICI · SBI · Axis · generic"]
    SNIFF --> FH{"SHA-256 of file<br/>seen for this tenant?"}
    FH -->|yes| REJ["409 — already imported"]
    FH -->|no| ROWS["Parse rows<br/>7 accepted date formats"]
    ROWS --> RH{"SHA-256 of<br/>tenant+date+desc+amount+type"}
    RH -->|seen| DUP["counted as duplicate"]
    RH -->|new| MERCH["extract_merchant()"]
    MERCH --> CAT["Categorise"]
    CAT --> STORE[("transactions")]
    STORE --> REC["refresh_recurring_flags()"]
    REC --> EV(["publish transactions.imported"])
```

**Two duplicate guards, both content-addressed.** A file-level hash stops the
same statement being imported twice; a row-level hash stops overlapping date
ranges from double-counting. Manual entries get a UUID-salted row hash so two
identical hand-entered coffees are *not* treated as duplicates of each other —
a real distinction the tests pin.

**Merchant extraction.** Indian bank narrations are hostile:
`UPI-SWIGGY-9876@ybl-AXIS BANK`. Five channel regexes (UPI, POS, NEFT/IMPS/RTGS,
ACH/NACH, ATM) strip the transport prefix, a noise pattern removes
`pvt|ltd|limited|private|india|payments|technologies|solutions`, and what
survives is title-cased. One subtlety is commented in the source: the
debit/credit marker in `ACH-D-...` must be followed by a separator, otherwise a
merchant beginning with D or C gets swallowed by the marker group.

**Categorisation is two layers, and the order matters.** The trained model runs
first; if its confidence is below **0.55** it abstains and a deterministic
keyword rule layer answers instead. Every transaction records
`category_source ∈ {rule, model, user}`, so you can always see which layer
decided — and a user override is final and audited.

**Recurring detection** groups debits by `(merchant, category)` and calls a group
recurring when it has ≥3 occurrences, a median gap inside one of three windows
(6–8, 25–35 or 80–100 days — weekly, monthly, quarterly) **and** an amount
coefficient of variation below 0.25. Both conditions are required: three random
₹500 payments to the same merchant are not a subscription.

**Anomaly detection** uses the **modified z-score**, not the standard one:

$$M_i = \frac{0.6745\,(x_i - \tilde{x})}{\mathrm{MAD}}, \qquad \mathrm{MAD} = \operatorname{median}(|x_i - \tilde{x}|)$$

A transaction is flagged at $M_i > 3.5$. Median and MAD are used because a mean
and standard deviation are dragged by the very outlier being hunted — one ₹2L
purchase inflates the standard deviation enough to hide itself. A **materiality
floor of 1% of monthly outflow** suppresses the statistically-odd-but-irrelevant
₹40 flag.

**Cashflow forecasting** is Holt's linear (double) exponential smoothing over up
to 24 months of net cashflow:

$$\ell_t = \alpha y_t + (1-\alpha)(\ell_{t-1} + b_{t-1}), \qquad b_t = \beta(\ell_t - \ell_{t-1}) + (1-\beta) b_{t-1}$$

The forecast band is $1.28 \cdot \mathrm{RMSE} \cdot \sqrt{h}$ — an ~80% interval
that widens with horizon. It refuses to forecast at all with fewer than four
months of history rather than extrapolating from noise.

<sup>Source: [`import_service.py`](backend/app/services/import_service.py) · [`bank_formats.py`](backend/app/services/bank_formats.py) · [`categorization.py`](backend/app/services/categorization.py) · [`recurring_service.py`](backend/app/services/recurring_service.py) · [`transaction_service.py`](backend/app/services/transaction_service.py)</sup>

---

### Invoices & Receivables

The lifecycle is a real state machine, declared as data in
[`models/invoicing.py`](backend/app/models/invoicing.py) and enforced in the
service. There is no code path that mutates `status` directly.

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> sent
    draft --> cancelled
    sent --> partially_paid
    sent --> paid
    sent --> cancelled
    partially_paid --> paid
    paid --> [*]
    cancelled --> [*]

    note right of partially_paid
        No cancellation once money
        has been received
    end note
    note right of paid
        Terminal. Paid invoices
        are immutable.
    end note
```

`overdue` is deliberately **not** a node in that graph. It is a derived view-state
of `sent`/`partially_paid` past its due date — stored so it can be queried and
indexed, but mapped back to its base state before any transition check. Modelling
it as a real state would have created illegal edges like `overdue → cancelled`.

Overpayment is rejected rather than clamped: recording ₹90,000 against a ₹85,000
balance is a data-entry error, and silently accepting it would corrupt
receivables. Aging buckets (0–30 / 31–60 / 61–90 / 90+) and reminder templates
are generated per invoice.

---

### Loan & Credit Center

Standard reducing-balance EMI, in `Decimal` throughout:

$$\mathrm{EMI} = \frac{P \cdot r \cdot (1+r)^{n}}{(1+r)^{n} - 1}, \qquad r = \frac{\text{annual rate}}{1200}$$

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/amortization-dark.png">
  <img alt="Left: a flat ₹26,035 EMI split into interest and principal over 240 months, with principal overtaking interest at month 143. Right: outstanding principal falling from ₹30L to zero." src="docs/assets/amortization-light.png">
</picture>

Both panels are computed by the shipped `amortization_schedule()` at figure-build
time — a ₹30L home loan at 8.5% over 20 years costs **₹32.5L in interest**, more
than the principal, and the principal component does not overtake the interest
component until **month 143 of 240**. That is the number worth internalising
before signing anything.

Two implementation details:

- **The final instalment absorbs rounding drift.** Twenty years of two-decimal
  rounding leaves a few rupees; the last row is adjusted so outstanding lands on
  exactly `0.00` rather than `0.03`.
- **Payment dates clamp to day ≤ 28**, so a loan starting on the 31st does not
  crash in February.

**FOIR** (Fixed Obligation to Income Ratio) drives every affordability verdict:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/foir-bands-dark.png">
  <img alt="FOIR bands: comfortable below 35 percent, stretched from 35 to 50 percent, rejected above 50 percent" src="docs/assets/foir-bands-light.png">
</picture>

The verdict is never a bare yes/no — it returns the ratio, the threshold it
crossed, a plain-English explanation, and the **maximum additional EMI** that
would still fit under the 50% ceiling. Refinancing simulation compares total
outgo on the current versus proposed terms and reports the break-even month,
including processing fees.

---

### Investment Center

**Diversification** is a normalised Herfindahl–Hirschman index blended with an
asset-class spread bonus:

$$\mathrm{HHI} = \sum_i w_i^2, \qquad \widehat{\mathrm{HHI}} = \frac{\mathrm{HHI} - 1/n}{1 - 1/n}$$

$$\text{score} = \underbrace{(1 - \widehat{\mathrm{HHI}}) \times 70}_{\text{spread across holdings}} + \underbrace{\frac{\min(\text{classes}, 5)}{5} \times 30}_{\text{spread across asset classes}}$$

Normalising by $1/n$ matters: raw HHI punishes a well-balanced 3-stock portfolio
for having only three stocks. The normalised form asks "how evenly spread is this,
*given* how many holdings there are", then adds a separate bonus for genuine
asset-class diversity — because ten equities is not diversification.

**Risk metrics** are computed from stored `asset_prices` history, on the
intersection of dates where *every* holding has a price:

| Metric | Definition | Guard |
|---|---|---|
| Annualised volatility | $\sigma_{\text{daily}} \sqrt{252}$ | — |
| Sharpe ratio | $(\bar{r}_{\text{ann}} - 0.065) / \sigma_{\text{ann}}$ | `None` if volatility is zero |
| Beta vs NIFTY50 | $\mathrm{Cov}(r_p, r_b) / \mathrm{Var}(r_b)$ | `None` unless ≥30 overlapping days, ≥20 aligned returns |
| 1-day 95% VaR | 5th percentile of the daily return distribution | Historical, not parametric |

Every metric returns `None` rather than a fabricated number when there is not
enough history, and the response carries a `data_note` stating how many
overlapping trading days it used. The risk-free rate is 6.5%, appropriate to
Indian government yields rather than a copied US default.

---

### Savings Goals

Progress bars lie by omission — 40% funded looks fine until you notice 80% of the
time is gone. Goal pacing compares saved against *expected-by-now*:

$$\text{expected} = \text{target} \times \min\left(\frac{\text{months elapsed}}{\text{months total}},\, 1\right)$$

$$\text{on track} \iff \text{saved} \ge \text{expected}, \qquad \text{monthly needed} = \frac{\text{remaining}}{\max(\text{months left},\, 0.5)}$$

So the UI can say *"₹12,000 behind schedule — ₹8,400/month to catch up"* instead
of showing a cheerful bar. Falling behind raises an insight; reaching the target
fires a celebration notification. A goal with no deadline is explicitly *not*
judged: `"No deadline — contribute at your own pace."`

---

## The Financial Health Engine

One explainable 0–100 score from eight weighted pillars, recomputed on every
state-changing event and persisted as a snapshot so the trend is real history
rather than a recomputation of today's data.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/health-pillars-dark.png">
  <img alt="Eight health pillars with their weights summing to 100 percent, and the score-to-grade bands from D below 45 to A+ above 85" src="docs/assets/health-pillars-light.png">
</picture>

| Pillar | Weight | How it scores | Full marks at |
|---|--:|---|---|
| **Savings rate** | 20% | mean net ÷ mean inflow over 6 months | 30% saved |
| **Emergency fund** | 15% | liquid (cash + debt holdings) ÷ monthly outflow | 6 months covered |
| **Debt burden** | 15% | $(1 - \mathrm{FOIR}/0.50) \times 100$ | no EMIs |
| **Cashflow stability** | 15% | share of the last 6 months that were cashflow-positive | every month positive |
| **Payment behaviour** | 10% | $(1 - 2 \times \text{overdue ratio}) \times 100$ | nothing overdue |
| **Investment diversification** | 10% | the HHI score above | well spread |
| **Budget adherence** | 10% | share of budgets on track this month | all on track |
| **Recurring load** | 5% | $(1 - \text{committed}/0.50) \times 100$ | nothing committed |

**Every pillar returns a human-readable `detail` alongside its number**, and the
whole `{score, weight, detail}` map is stored as JSON on the snapshot. That is
what makes the score explainable rather than a black box — the UI never has to
guess why it moved:

> *"Saving 18% of inflows over the last 6 months (target 30%)."*
> *"EMIs consume 41% of monthly income across 2 active loans."*
> *"Liquid assets cover 2.3 months of spending (target 6)."*

**Empty state is handled honestly.** A brand-new tenant with no data scores
**neutral (50–70) rather than zero**, with details that say so
(`"No transaction history yet — neutral score."`). Scoring an empty account as
0/100 would be both wrong and demoralising.

---

## The Insight Engine

Not a chatbot. Eight deterministic analyzers that each emit *explained* findings:

| Analyzer | Watches for |
|---|---|
| `spending_anomalies` | Modified-z outliers above the materiality floor |
| `cashflow_risks` | Projected negative months from the Holt forecast — `critical` when even the upper band is negative |
| `debt_warnings` | FOIR crossing the comfortable and stretched thresholds |
| `subscription_waste` | Detected subscriptions totalling more than 10% of monthly income |
| `collection_risks` | Invoices aging toward or past their due date |
| `investment_insights` | Single-position concentration, and ≥2 asset classes outside the 5% target band |
| `budget_recommendations` | Budgets already exceeded this month, or no budget set at all |
| `savings_goals` | Goals that have fallen behind their required pace |

Three properties make them usable rather than noisy:

- **Every insight carries a `dedupe_key`.** Analyzers run on *every* state-changing
  event; without deduplication you would accumulate a new "FOIR is high" card per
  request. Instead the existing active insight is updated in place, and only
  genuinely new findings increment the created count.
- **Every insight must explain itself.** The `explanation` column is not nullable
  by convention — an insight that cannot say *why* does not ship.
- **One failing analyzer cannot kill the batch.** Each is wrapped individually;
  a crash is logged and the other seven still run.

Insights self-resolve. When you collect an overdue invoice, the collection-risk
analyzer simply stops emitting that candidate — the card disappears without
anyone dismissing it.

---

## Machine learning

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/categorizer-f1-dark.png">
  <img alt="Per-class F1 for the expense categoriser, 18 of 20 classes at 1.000 with insurance at 0.966 and transport at 0.968, macro F1 0.9967" src="docs/assets/categorizer-f1-light.png">
</picture>

**These are ceiling numbers and the README says so.** The corpus is 1,200
narrations generated deterministically (seed 7) from 100+ templates modelled on
real Indian bank formats. Near-perfect F1 on synthetic data means the model
learned the templates, not that it will hit 99.7% on your bank statement. This is
exactly why the confidence threshold and rule fallback exist.

**The artifact is JSON, not a pickle.** `ml/train_categorizer.py` trains a
Multinomial Naive Bayes (α = 0.5) with scikit-learn, then exports the log-priors
and log-likelihoods to `ml/artifacts/categorizer.json`. Inference in the API is
pure Python. That buys three things:

1. **No scikit-learn in the API runtime** — a smaller image and one less
   dependency chain to keep patched.
2. **No pickle version drift** — the classic failure where a model trained on
   sklearn 1.3 silently misbehaves or refuses to load on 1.5.
3. **A reviewable diff.** A model update shows up in `git diff` as changed
   numbers, not as an opaque binary blob.

**CI proves the artifact is reproducible**: it retrains from scratch and asserts
the regenerated JSON is byte-identical to the committed one. A stale or
hand-edited artifact fails the build.

Five [model cards](ml/model_cards/) document intended use, training data,
metrics, and limitations for the categoriser, cashflow forecaster, anomaly
detector, recurring detector, and health score.

---

## API reference

**65 endpoints** across 9 routers under `/api/v1`, plus an unversioned
`/healthz` probe on the app itself. Interactive docs at `/docs`, OpenAPI at
`/openapi.json`.

Roles below are the *minimum* required — the hierarchy is additive, so `member+`
means member, advisor, accountant, admin and owner all pass.

<details open>
<summary><b>Auth</b> — <code>/auth</code></summary>

| Method | Path | Role | Notes |
|---|---|---|---|
| `POST` | `/auth/register` | public | Creates tenant + owner, returns token pair |
| `POST` | `/auth/login` | public | Uniform timing on unknown email |
| `POST` | `/auth/refresh` | public | Refresh token only — type-guarded |
| `GET` | `/auth/me` | any | Current profile |
| `PATCH` | `/auth/me` | any | Update name, monthly income |
| `POST` | `/auth/users` | admin+ | Invite a team member |
| `GET` | `/auth/users` | admin+ | List tenant users |

</details>

<details>
<summary><b>Transactions & budgets</b> — <code>/transactions</code>, <code>/budgets</code> (17)</summary>

| Method | Path | Role |
|---|---|---|
| `GET` | `/transactions` | any |
| `POST` | `/transactions` | member+ |
| `PUT` `PATCH` `DELETE` | `/transactions/{id}` | member+ |
| `GET` | `/transactions/export` | any |
| `POST` | `/transactions/import` | member+ |
| `GET` | `/transactions/imports` | any |
| `GET` | `/transactions/cashflow` · `/forecast` · `/anomalies` · `/recurring` · `/spending` | any |
| `GET` `PUT` `DELETE` | `/budgets` | any / member+ |

</details>

<details>
<summary><b>Invoices & clients</b> — <code>/invoices</code>, <code>/clients</code> (11)</summary>

| Method | Path | Role |
|---|---|---|
| `GET` `POST` `PUT` | `/clients` | any / accountant+ |
| `GET` `POST` | `/invoices` | any / accountant+ |
| `GET` | `/invoices/receivables` | any |
| `GET` `PUT` | `/invoices/{id}` | any / accountant+ |
| `POST` | `/invoices/{id}/send` · `/cancel` · `/payments` | accountant+ |
| `GET` | `/invoices/{id}/reminder` | any |

</details>

<details>
<summary><b>Loans</b> — <code>/loans</code> (7)</summary>

| Method | Path | Role |
|---|---|---|
| `GET` `POST` | `/loans` | any / member+ |
| `POST` | `/loans/{id}/close` | member+ |
| `GET` | `/loans/overview` · `/loans/{id}/schedule` | any |
| `POST` | `/loans/affordability` · `/loans/refinance` | any |

</details>

<details>
<summary><b>Investments</b> — <code>/investments</code> (7)</summary>

| Method | Path | Role |
|---|---|---|
| `GET` `POST` | `/investments/portfolios` | any / member+ |
| `POST` | `/investments/portfolios/{id}/holdings` | member+ |
| `DELETE` | `/investments/holdings/{id}` | member+ |
| `GET` | `/investments/overview` · `/risk` · `/rebalance` | any |

</details>

<details>
<summary><b>Goals</b> — <code>/goals</code> (5)</summary>

| Method | Path | Role |
|---|---|---|
| `GET` `POST` | `/goals` | any / member+ |
| `DELETE` | `/goals/{id}` | member+ |
| `GET` `POST` | `/goals/{id}/contributions` | any / member+ |

</details>

<details>
<summary><b>Platform</b> — dashboard, health, insights, search, audit (11)</summary>

| Method | Path | Role |
|---|---|---|
| `GET` | `/dashboard` | any |
| `GET` `POST` | `/health-score` · `/health-score/recompute` · `/health-score/history` | any |
| `GET` `POST` | `/insights` · `/insights/refresh` · `/insights/{id}/dismiss` | any |
| `GET` `POST` | `/notifications` · `/notifications/read` | any |
| `GET` | `/search` | any |
| `GET` | `/audit` | **admin+** |
| `GET` | `/healthz` | public |

</details>

---

## Security model

| Control | Implementation |
|---|---|
| **Password storage** | bcrypt with per-password salt (`bcrypt.gensalt()`) |
| **Tokens** | JWT HS256, access 30 min / refresh 14 days, with a `type` claim so a refresh token can never be used as an access token |
| **Algorithm confusion** | `jwt.decode(..., algorithms=["HS256"])` — an explicit allowlist, so `alg: none` and RS/HS confusion attacks are rejected |
| **Signing key** | Refuses to boot when `ENVIRONMENT=production` and `SECRET_KEY` is still the placeholder |
| **Tenant isolation** | Every query scopes on `user.tenant_id` read from the database, never from the token claim |
| **Cross-tenant reads** | Return **404, not 403** — a 403 would confirm the row exists |
| **RBAC** | 6-level hierarchy, enforced by a dependency, not by hand-rolled checks |
| **Rate limiting** | Fixed window per IP, separate buckets for `auth` and `api`; Redis when configured, in-process otherwise |
| **Login timing** | An unknown email is verified against a dummy hash so response time does not reveal whether an account exists |
| **Security headers** | `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Permissions-Policy`, plus HSTS in production |
| **CORS** | Explicit origin allowlist from env; an empty setting allows nothing (fails closed) |
| **Audit trail** | Every mutation writes `who · what · when · trigger`; derived-state changes are logged too |

**Role hierarchy** — most to least privileged, permissions additive downward:

```
owner  →  admin  →  accountant  →  advisor  →  member  →  viewer
```

<details>
<summary><b>The signing-key guard, and why it exists</b></summary>

`SECRET_KEY` defaults to `change-me-in-production` so local development needs
zero configuration. But that value is **public in this repository** — every JWT
signed with it is forgeable by anyone who can read GitHub, which is enough to
mint a token for any account in any tenant.

Docker Compose already refused to start without `SECRET_KEY`
(`${SECRET_KEY:?set SECRET_KEY in .env}`), but a bare
`ENVIRONMENT=production uvicorn app.main:app` did not. Settings now reject the
placeholder outright in production:

```
SECRET_KEY is still the placeholder value while ENVIRONMENT=production.
Set it to a long random string, e.g. `openssl rand -hex 32`.
```

Development and test environments still boot on the default, which is the whole
point of having one. Pinned by `backend/tests/test_config.py`.

</details>

---

## Frontend architecture

```mermaid
flowchart TB
    MAIN["main.tsx<br/>QueryClient · Router · AuthProvider · ToastProvider"]
    MAIN --> LAYOUT["Layout<br/>grouped sidebar · mobile drawer · ⌘K palette"]
    LAYOUT --> PAGES["9 pages"]
    PAGES --> API["lib/api.ts<br/>axios + interceptors"]
    API --> STORE["tokenStore<br/>localStorage"]
    API -->|401| REFRESH["single-flight refresh"]
    PAGES --> RQ["TanStack Query<br/>cache · invalidation"]
    RQ --> API
```

| Concern | Choice | Why |
|---|---|---|
| Server state | TanStack Query | Mutations invalidate query keys, so one payment refreshes dashboard, invoices *and* health together |
| Auth | React context + `localStorage` | Token survives reload; `loading` starts `true` so guarded routes never flash the login page |
| Token refresh | Single-flight promise (`refreshing ??=`) | A burst of parallel 401s triggers exactly **one** refresh call, then all retry |
| Errors | `apiErrorMessage()` | Flattens FastAPI's nested `detail` array into one readable line |
| Money | `inr()` via `Intl.NumberFormat('en-IN')` | Lakh/crore grouping — ₹12,34,567, not ₹1,234,567 |
| Charts | Recharts + themed tooltip | Re-themed for dark mode, not colour-inverted |
| Bundle | Manual chunks: react / charts / data | Charts are 410 kB and only needed on 4 of 9 pages |

A detail worth calling out: **a 401 on the login page does not redirect.** A wrong
password *is* a 401, and redirecting would reload the page and wipe the error
message the user needs to read. Pinned by a test.

---

## Testing

**121 tests**, no services required — both suites run against in-memory fixtures,
so a fresh clone verifies itself.

```bash
cd backend  && pytest        # 73 tests
cd frontend && npm test      # 48 tests
```

| Suite | Covers |
|---|---|
| `backend/tests/test_auth.py` | Registration, login, refresh-token type guard, RBAC boundaries, tenant isolation |
| `backend/tests/test_expenses.py` | Import dedup (file and row level), manual CRUD, categorisation, export, budgets |
| `backend/tests/test_invoices.py` | Every legal and illegal lifecycle transition, overpayment rejection, immutability of paid invoices, aging |
| `backend/tests/test_loans_investments.py` | EMI against known values, amortisation closing at zero, FOIR verdicts, Sharpe/beta/VaR guards |
| `backend/tests/test_self_tracker.py` | Goal pacing, contribution lifecycle, dedup safety for identical manual entries |
| `backend/tests/test_platform.py` | Event chain end-to-end, health recomputation, insight dedup, audit trail |
| `backend/tests/test_config.py` | The production signing-key guard, CORS parsing, declared defaults |
| `frontend/src/lib/api.test.ts` | Token storage, bearer interceptor, the whole 401 refresh flow, error flattening, `en-IN` formatting |
| `frontend/src/lib/auth.test.tsx` | Mount, session restore, login, register, logout, the loading gate |
| `frontend/src/lib/categoryMeta.test.ts` | Every backend category has a chip; unknown categories fall back |

CI additionally re-runs the backend suite against **PostgreSQL 16** and retrains
the ML artifact to prove reproducibility.

---

## Running it

### One command (Docker)

```bash
cp .env.example .env       # set SECRET_KEY + POSTGRES_PASSWORD
docker compose up --build
```

Web at **http://localhost:3000**, API docs at **http://localhost:8000/docs**.
Demo workspace: **demo@finsight360.in / demo1234**.

Four services: `db` (PostgreSQL 16), `redis`, `api` (FastAPI), `web` (nginx
serving the built SPA and proxying `/api`).

### Zero-dependency local dev

No Docker, no PostgreSQL, no Redis — SQLite and an in-process cache take over
automatically.

```bash
# API
cd backend
python -m venv .venv && .venv\Scripts\activate     # or: source .venv/bin/activate
pip install -r requirements-dev.txt
python -m app.seed.demo                            # optional: 9 months of demo data
uvicorn app.main:app --port 8000

# Web
cd ../frontend
npm install && npm run dev                         # http://localhost:5173
```

### Environment

| Variable | Default | Notes |
|---|---|---|
| `SECRET_KEY` | `change-me-in-production` | **Required in production** — boot fails otherwise |
| `ENVIRONMENT` | `development` | `development` · `test` · `production` |
| `DATABASE_URL` | `sqlite:///./finsight.db` | Compose overrides with PostgreSQL |
| `REDIS_URL` | *(empty)* | Empty = in-process rate limiting |
| `ACCESS_TOKEN_MINUTES` / `REFRESH_TOKEN_DAYS` | `30` / `14` | |
| `RATE_LIMIT_REQUESTS` / `RATE_LIMIT_WINDOW_SECONDS` | `120` / `60` | Per IP, per bucket |
| `CORS_ORIGINS` | `localhost:5173,127.0.0.1:5173` | Comma-separated; empty allows nothing |
| `SEED_ON_STARTUP` | `false` | Creates the demo workspace at boot |

---

## Deployment & CI

Four jobs on every push and pull request:

```mermaid
flowchart LR
    P["push / PR"] --> B["Backend<br/>ruff + pytest on SQLite"]
    P --> PG["Backend<br/>pytest on PostgreSQL 16"]
    P --> F["Frontend<br/>tsc + vitest + build"]
    P --> M["ML<br/>retrain, assert artifact byte-identical"]
```

The dual-database job is not ceremony. SQLite and PostgreSQL disagree on
`NUMERIC` handling, date types and constraint timing — testing only one lets a
production-only bug through.

More: [ARCHITECTURE](docs/ARCHITECTURE.md) · [API](docs/API.md) ·
[DEPLOYMENT](docs/DEPLOYMENT.md) · [DEVELOPER GUIDE](docs/DEVELOPER_GUIDE.md) ·
[SECURITY](docs/SECURITY.md) · [ROADMAP](docs/ROADMAP.md) ·
[CHANGELOG](CHANGELOG.md)

---

## Project structure

```
.
├── backend/
│   ├── app/
│   │   ├── api/v1/          9 routers, 65 endpoints
│   │   ├── core/            config · database · security · deps · events · rate limit
│   │   ├── models/          19 SQLAlchemy tables across 7 modules
│   │   ├── schemas/         Pydantic request/response contracts
│   │   ├── services/        17 services — all business rules and finance math
│   │   ├── seed/demo.py     9 months of generated demo data
│   │   └── main.py          app factory, middleware, router wiring
│   └── tests/               73 tests
├── frontend/
│   └── src/
│       ├── pages/           9 pages
│       ├── components/      Layout · ui · CommandPalette · ChartTooltip
│       ├── lib/             api · auth · toast · types · categoryMeta
│       └── test/            vitest setup
├── ml/
│   ├── train_categorizer.py Reproducible (seed 7) training pipeline
│   ├── artifacts/           categorizer.json + metrics
│   └── model_cards/         5 model cards
├── scripts/
│   └── make_docs_figures.py Regenerates docs/assets/ from live code
├── docs/                    Architecture, API, deployment, security, roadmap
└── docker-compose.yml       db · redis · api · web
```

### Regenerating the artwork

```bash
pip install matplotlib                 # the only extra dependency
python scripts/make_docs_figures.py    # the four measured diagrams, light + dark
node frontend/scripts/shoot.mjs        # the nine app screenshots
```

Both are idempotent. The figures read pillar weights, FOIR thresholds,
amortisation output and classifier metrics out of the running code at build
time, so a diagram cannot silently drift away from the behaviour it describes.

---

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) and the
[Code of Conduct](CODE_OF_CONDUCT.md). Both suites must be green and `ruff` clean.

## License

MIT — see [LICENSE](LICENSE).
