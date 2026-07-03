# FinSight 360 — Security Guide

## Threat model (V1 scope)

Assets: financial records per tenant, credentials, session tokens.
Adversaries considered: unauthenticated internet users, authenticated users
of *other* tenants, lower-privileged users within a tenant, and
credential-stuffing bots. Out of scope at V1: malicious insiders with DB
access, supply-chain attacks, DoS beyond basic rate limiting.

## Controls

### Authentication
- **bcrypt** password hashing (cost 12, per-password salt).
- **JWT** access tokens (30 min) with `tenant_id` + `role` claims; refresh
  tokens (14 d) carry `type=refresh` and are rejected wherever an access
  token is expected (tested).
- Login verifies a dummy hash when the email is unknown → uniform response
  timing against user enumeration.
- Registration/login errors never reveal whether the email exists beyond the
  409 required by signup UX.

### Authorization
- Role hierarchy `owner > admin > accountant > advisor > member > viewer`
  enforced via `require_role` dependencies; write endpoints declare their
  minimum role explicitly.
- **Tenant isolation**: services filter every query by the caller's
  `tenant_id`; cross-tenant object access returns **404** so existence is
  not leaked. Covered by dedicated tests (invoices, search).

### Input & data handling
- Pydantic v2 validation on every request body/query (lengths, ranges,
  regex-constrained enums).
- SQLAlchemy parameterized queries throughout — no string SQL.
- CSV imports: 5 MB cap, format allow-list, per-row parse isolation
  (a bad row increments `error_count`, never crashes the batch), content
  hashing against duplicate ingestion.
- Money handled as `Decimal` — no float rounding exploits.

### Transport & headers
- `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`,
  `Referrer-Policy: no-referrer`, `Permissions-Policy` lockdown on every
  response; HSTS in production.
- CORS restricted to configured origins.

### Abuse resistance
- Fixed-window rate limiting per client IP (Redis-backed when available,
  in-process otherwise); auth endpoints in a separate bucket.

### Audit & accountability
- Every critical mutation writes an `audit_logs` row (actor, action, entity,
  metadata); event subscribers add derived-state entries (health recalc,
  insight generation) naming their trigger.
- Audit read access requires `admin+`.

### Secrets & configuration
- All secrets via environment (`.env` git-ignored, `.env.example` documented).
- `SECRET_KEY` has an unsafe dev default by design (zero-config local boot);
  Docker Compose **refuses to start** without one
  (`${SECRET_KEY:?…}`).

## Known gaps (tracked in ROADMAP)

| Gap | Mitigation today | Plan |
|---|---|---|
| Refresh tokens are stateless (no server-side revocation) | 14-day expiry; type-guarded | jti deny-list in Redis |
| No MFA | strong password policy (min 8) | TOTP post-V1 |
| No field-level encryption at rest | DB-level access control | pgcrypto for PII columns |
| SPA stores tokens in localStorage | short access-token life, strict CSP-ready headers | httpOnly cookie mode |

## Reporting

Found something? Open a private security advisory on GitHub or email the
maintainer. Please do not open public issues for vulnerabilities.
