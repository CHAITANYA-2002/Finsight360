# FinSight 360 — Deployment Guide

## Option A — Docker Compose (recommended)

```bash
cp .env.example .env
# REQUIRED: set SECRET_KEY (openssl rand -hex 32) and POSTGRES_PASSWORD
docker compose up --build -d
```

| Service | Image | Port | Notes |
|---|---|---|---|
| `web` | nginx + built SPA | 3000 | proxies `/api/` → `api:8000` |
| `api` | python:3.11-slim | 8000 | health-checked `/healthz`, non-root user |
| `db` | postgres:16-alpine | — | volume `pgdata`, pg_isready gate |
| `redis` | redis:7-alpine | — | rate limiting / cache |

`SEED_ON_STARTUP=true` (default in compose) creates the demo workspace
**demo@finsight360.in / demo1234** on first boot; set `false` for real use.

Verify: `curl localhost:8000/healthz` → `{"status":"ok"}` and open
http://localhost:3000.

## Option B — bare metal / VM

```bash
# API
cd backend
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL=postgresql+psycopg2://user:pass@host:5432/finsight
export REDIS_URL=redis://localhost:6379/0
export SECRET_KEY=$(openssl rand -hex 32)
export ENVIRONMENT=production
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2

# Web — build static assets, serve with any web server
cd frontend && npm ci && npm run build   # → dist/
```

Point your reverse proxy at `dist/` with an SPA fallback and proxy `/api/`
to the API (see `frontend/nginx.conf` for a reference config).

## Environment reference

| Variable | Default | Purpose |
|---|---|---|
| `SECRET_KEY` | unsafe dev value | JWT signing — **must** be set in production |
| `DATABASE_URL` | `sqlite:///./finsight.db` | any SQLAlchemy URL; Postgres in production |
| `REDIS_URL` | *(empty)* | empty → in-process rate-limit fallback |
| `ENVIRONMENT` | `development` | `production` enables JSON logs + HSTS |
| `CORS_ORIGINS` | localhost dev ports | comma-separated allow-list |
| `ACCESS_TOKEN_MINUTES` / `REFRESH_TOKEN_DAYS` | 30 / 14 | token lifetimes |
| `RATE_LIMIT_REQUESTS` / `RATE_LIMIT_WINDOW_SECONDS` | 120 / 60 | per-IP budget |
| `SEED_ON_STARTUP` | `false` | demo workspace on boot |

## Operations

- **Health**: `GET /healthz` (liveness); Docker healthchecks on all services.
- **Logs**: structured JSON on stdout in production — ship with any collector.
- **Schema**: created from SQLAlchemy metadata at startup (idempotent). The
  Alembic migration chain begins with the first post-release schema change —
  see ROADMAP.
- **Backups**: PostgreSQL volume `pgdata`; standard `pg_dump` applies. ML
  artifacts are versioned in git (small JSON) — nothing to back up.
- **Scaling**: API is stateless (JWT) → horizontal replicas behind a load
  balancer; set `REDIS_URL` so rate limiting is shared. Event handlers are
  in-process; heavy analytics move to a worker per ROADMAP.
