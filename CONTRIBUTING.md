# Contributing to FinSight 360

Thanks for your interest! This project values correctness and explainability
over feature count — contributions are reviewed against that bar.

## Getting started

```bash
git clone https://github.com/CHAITANYA-2002/Finsight360
cd finsight360/backend
python -m venv .venv && source .venv/bin/activate   # .venv\Scripts\activate on Windows
pip install -r requirements-dev.txt
pytest -q          # must be green before you start
cd ../frontend && npm install && npm run dev
```

Read [docs/DEVELOPER_GUIDE.md](docs/DEVELOPER_GUIDE.md) — especially the
ground rules (Decimal money, tenant scoping, audit + events on mutations)
and the "how to add a module" pattern.

## Pull requests

1. Branch from `main`: `feat/<short-name>` or `fix/<short-name>`.
2. Keep PRs focused — one behavior change per PR.
3. **Every business rule needs a test that proves its rejection path**, not
   just its happy path.
4. `pytest`, `ruff check app tests`, and `npm run build` must pass locally;
   CI runs them plus a PostgreSQL matrix and the ML reproducibility gate.
5. If you touch a model's behavior, update its model card in
   `ml/model_cards/` — stale cards are treated as bugs.
6. Conventional commit messages: `feat:`, `fix:`, `docs:`, `test:`, `chore:`.

## What makes a good contribution here

- Business rules that real financial software needs (with citations if
  domain-specific, e.g. RBI/GST rules).
- Bank format additions to `bank_formats.py` with a sample header in tests.
- Insight analyzers that explain themselves and dedupe properly.
- Accessibility and keyboard-flow improvements in the workspace.

## What gets declined

- Features that bypass the service layer or the event bus.
- Float money math, unscoped queries, unaudited mutations.
- ML that can't explain itself or fabricates numbers when data is missing.

## Questions

Open a GitHub Discussion or issue. For security reports, see
[docs/SECURITY.md](docs/SECURITY.md#reporting).
