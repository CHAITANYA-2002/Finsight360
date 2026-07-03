# FinSight 360 — Developer Guide

## Codebase tour

```
backend/
  app/
    core/          config, database (dual-mode), security (JWT/bcrypt),
                   events (bus), deps (auth/RBAC), rate_limit, logging
    models/        SQLAlchemy 2.0 mappers — facts only, no derivations
    schemas/       Pydantic v2 request/response contracts
    api/v1/        thin routers: validate → service → respond
    services/      ALL business logic, tenant scoping, audit, events
    seed/          deterministic demo dataset
  tests/           behavior-level API tests (45)
frontend/
  src/
    lib/           api client (token refresh), auth context, types
    components/    Layout, CommandPalette, ui primitives
    pages/         one file per module
ml/
  train_*.py       reproducible training pipelines
  artifacts/       committed JSON model exports + metrics
  model_cards/     honest per-model documentation
docs/              architecture, api, security, deployment, roadmap
```

## Ground rules

1. **Money is `Decimal`.** Any float in a financial computation is a bug.
   Quantize to 2 places before persisting.
2. **Tenant-scope every query.** Services take `tenant_id` (or a `User`) and
   filter on it; cross-tenant lookups return 404 via the service, never 403.
3. **Routers stay thin.** If a router grows an `if`, it probably belongs in a
   service.
4. **Mutations audit + publish.** Any state change a user would care about
   writes `write_audit(...)`; anything that alters financial state publishes
   a domain event so health/insights stay live.
5. **Models don't compute.** EMI, balances, totals live in services — the DB
   stores facts.
6. **ML must abstain honestly.** Below-threshold predictions fall to rules;
   missing history returns `null` + `data_note`, never a fabricated number.

## Workflows

```bash
# backend loop
cd backend && .venv/Scripts/activate
pytest -q                     # run tests (SQLite, self-contained)
ruff check app tests          # lint
uvicorn app.main:app --reload --port 8001

# frontend loop
cd frontend
npm run dev                   # Vite dev server, /api proxied to :8001
npm run build                 # typecheck + production build

# retrain ML
pip install -r ml/requirements.txt
python ml/train_categorizer.py    # deterministic — commit artifact + metrics
```

## How to add a module (the established pattern)

1. **Model** in `app/models/<domain>.py` — include `tenant_id`, add to
   `models/__init__.py`.
2. **Schemas** in `app/schemas/<domain>.py`.
3. **Service** in `app/services/<domain>_service.py` — business rules,
   tenant scoping, `write_audit`, `bus.publish` for state changes.
4. **Router** in `app/api/v1/<domain>.py` — declare minimum roles; register
   in `app/main.py`.
5. **Wire events**: if the module changes financial state, add its event to
   `event_wiring.STATE_CHANGING_EVENTS` and (optionally) a health pillar /
   insight analyzer.
6. **Tests**: happy path, each business rule's rejection, tenant isolation,
   and the event chain (audit contains `health.recalculated` with your
   trigger).
7. **Frontend page** under `src/pages/`, nav entry in `Layout.tsx`, command
   palette entry in `CommandPalette.tsx`.

## Testing philosophy

Tests hit the real API surface (TestClient + SQLite) rather than mocking
services — the suite proves behavior: state machines, money math, RBAC,
dedup, isolation, and the connected-event graph. Keep new tests at that
level; unit-test only pure math (see the EMI tests).

## Conventions

- Python: ruff-clean, type-hinted signatures, docstrings explain *why*.
- Errors: business-rule violations → 409; validation → 422; missing → 404.
- TS: strict mode, no `any`, server money stays `string` until display
  (`inr()` helper).
- Commits: conventional (`feat:`, `fix:`, `docs:`…), imperative mood.
