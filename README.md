# Briefline

<img src="frontend/public/logo.svg" alt="Briefline" height="48" />

*Project Change Desk for real-estate teams: one approved brief, every team aligned.*

Design uploads a revised project brief → AI identifies the changes → an authorised reviewer approves or rejects each one → Marketing/Sales see approved changes and get in-app alerts. Multi-tenant (Alpha, Beta, …) on **one codebase**.

**Status:** backend (Django + DRF) and frontend (Next.js) are implemented. Backend has 24 automated tests; the frontend passes lint/build and was exercised end to end through the proxy.

## Architecture

```
Next.js (UI)  ──/api proxy──►  Django + DRF  ──►  PostgreSQL
                                        │
                                        └──►  OpenAI (server-side only; key in env)
```

| App | Responsibility |
|---|---|
| `accounts` | Global `User` (email login), session login/logout, `/me` |
| `tenancy` | `Organisation`, `OrganisationSettings` (branding, approval policy, limits), `Department` |
| `rbac` | `Permission`, `Role`, `RolePermission`, `Membership` (user ↔ org ↔ role ↔ department), the DRF permission class |
| `projects` | `Project`, immutable `DocumentVersion`, rule-based `VersionFact`, file parsing, current state |
| `changes` | `Comparison`, `AIRun`, `Change`, `ChangeImpact`, `Decision`; AI client/validators; compare + review services |
| `alerts` | Per-recipient in-app `Alert` |
| `audit` | Append-only `AuditLog` |

### Isolation and RBAC (the important bits)
- Every tenant table has `org` and goes through `Model.objects.for_org(org)`. The org comes from the caller's **Membership**, never from request input (`X-Org-Slug` is only accepted if the user is a member).
- Objects of another org return **404**, indistinguishable from missing ones.
- Code checks **permission codes** (e.g. `change.review`), never role names. Roles are data; orgs can create custom roles. A role manager can only grant permissions they hold (escalation guard).
- `HasOrgPermission` is **deny-by-default**: a view without `required_permissions` is inaccessible.
- Approval can only happen in `apps/changes/services/review.py::decide_change` (transaction + row lock, status check, self-approval ban, append-only `Decision` history).

### AI safety
Output is validated against a strict schema, then checked against the source documents (`changes/ai/validators.py`): identical/contradicted changes are dropped, quotes that are not in the document are flagged `evidence_verified=false`, unverifiable changes are marked `is_inferred`, unknown departments are dropped. Every call is logged in `AIRun` (tokens, latency, errors, validation notes). Failures (timeout, provider error, invalid output) leave the comparison `failed` with **no partial changes**; `POST /comparisons/{id}/retry` re-runs it.

## Run locally

Backend (terminal 1):
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
copy .env.example .env            # then edit: set SECRET_KEY; AI_PROVIDER=fake needs no API key
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py reset_demo --password <choose-a-password>
.\.venv\Scripts\python.exe manage.py runserver
```
In `backend/.env`, `CSRF_TRUSTED_ORIGINS` must include the frontend origin (`http://localhost:3000`).

Frontend (terminal 2):
```powershell
cd frontend
npm install
npm run dev            # http://localhost:3000
```
`BACKEND_URL` (default `http://127.0.0.1:8000`) tells Next.js where to proxy `/api/*`. The browser only talks to the Next.js origin, so the session and CSRF cookies are same-origin.

Design: the UI follows the FUTÉ brand language (paper `#f1eee8`, ink `#151513`, red `#c8192f`, sand `#d6cfc5`; Georgia serif display type; square corners; uppercase tracked labels). Tokens live in `frontend/app/globals.css`. Each organisation's `primary_color` (from its YAML/settings) accents the shell, so tenants are visually distinct (Alpha red, Beta teal). Wording is deliberately plain and buyer/team-centred ("approved vision", "who needs to act").

Frontend pages: `/` (public landing page with an in-browser interactive demo using the sample briefs; the main button becomes "Open dashboard" when signed in), `/login`, `/dashboard` (role-aware home), `/projects`, `/projects/[id]` (versions, upload, AI comparison + retry, current state), `/review` (pending/rejected, approve/reject with comment), `/changes/[id]` (detail + decision history), `/feed` (approved changes), `/alerts`, `/admin` (settings, members, roles, audit log). Navigation items follow the user's permissions, but the server enforces everything.

API docs: `http://localhost:8000/api/v1/docs`. Test accounts (from `backend/seed/orgs/*.yaml`): `designer@alpha.test`, `reviewer@alpha.test`, `marketing@alpha.test`, `reviewer@beta.test`, plus `orgadmin@alpha.test` (extra, for the admin screens). Passwords are never stored in the repo.

PostgreSQL: set `DATABASE_URL=postgres://changedesk:changedesk@localhost:5432/changedesk` (see `docker-compose.yml`). SQLite is only the zero-setup fallback.

Real AI: set `AI_PROVIDER=openai`, `OPENAI_API_KEY`, optionally `OPENAI_MODEL`.

## Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest
```
`tests/test_access_control.py` (isolation + roles), `tests/test_workflow.py` (end-to-end review flow), `tests/test_ai_and_files.py` (AI validation, timeout/retry, bad files, quota), `tests/test_rbac_admin.py` (roles, members, onboarding). AI is faked in tests. `TEST_DATABASE_URL=postgres://...` runs them on PostgreSQL.

## Onboarding an organisation (no code change)

```powershell
.\.venv\Scripts\python.exe manage.py onboard_org seed\orgs\beta.yaml
```
Idempotent. Orgs are rows + settings; 100 orgs = 100 rows, same codebase.

## API summary (`/api/v1`)

`auth/{csrf,login,logout}` · `me` · `org`, `org/settings`, `org/departments`, `org/members`, `org/roles`, `org/permissions` · `projects`, `projects/{id}/versions`, `projects/{id}/comparisons`, `projects/{id}/current-state`, `versions/{id}` · `comparisons/{id}`, `…/retry`, `…/runs` · `changes`, `changes/{id}`, `changes/{id}/approve|reject|decisions` · `feed` · `alerts`, `alerts/unread-count`, `alerts/{id}/read`, `alerts/read-all` · `audit-logs` · `health`, `health/ready`, `schema`, `docs`.

Errors use `{"error": {"code", "message", "details"}}`. A failed AI run is still a stored, retryable comparison (HTTP 200/201 with `status: "failed"` and `error_code`).

Session auth uses CSRF: send `X-CSRFToken` (from the `csrftoken` cookie, set by `GET auth/csrf`) on unsafe requests.

## Security summary
- **Isolation and permissions:** every tenant query is org-scoped (cross-org objects return 404); permissions are checked on the server and deny by default; approval has a single locked code path; roles cannot grant permissions the grantor lacks.
- **Authentication:** session cookies (`Secure`, `HttpOnly`, `SameSite=Lax`), CSRF enforced, session rotated on login, generic login errors.
- **Brute-force protection:** database-backed lockout per email (5 failures / 15 min) plus per-IP when the proxy chain is trusted. It does not trust `X-Forwarded-For` by default, so spoofing the header cannot bypass it. Covered by tests.
- **Audit trail:** uploads, comparisons, decisions, role and member changes, plus sign-ins, failed sign-ins and lockouts are recorded against the user's organisation, with the role/member named in the details. Sign-in responses are identical for known and unknown emails.
- **Hardening:** Django admin and API docs are not mounted in production; exact `ALLOWED_HOSTS`; HSTS; the frontend sends CSP (`frame-ancestors 'none'`, restricted sources), `X-Frame-Options`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`.
- **Secrets:** environment variables only; the app refuses to start in production with the default `SECRET_KEY`.
- **Dependencies:** `npm audit` and `pip-audit` reported no known vulnerabilities when last run.
- **Not built (would do before an enterprise release):** MFA, password reset, session idle timeout, nonce-based CSP (the current CSP allows inline scripts for Next.js hydration), tenant-consent invitations for adding existing users, PDF page/time limits, centralised audit-log export, and an external penetration test.

## Known limitations
- Comparisons run synchronously inside the request (timeout `AI_TIMEOUT_SECONDS`); move `execute()` to a worker for production.
- Comparisons are between two chosen versions; a later version is not diffed against the *approved* state.
- Baseline/current state relies on simple `Key: value.` parsing of documents.
- OpenAPI schema generates but several `APIView`s lack serializer annotations (warnings).
- Verified on SQLite only so far; PostgreSQL run pending (Docker was not running).

## Disclosure (fill in before submitting)
- AI assistance: built with Claude Code; the author must review and be able to explain every part.
- Third-party libraries: Django, DRF, drf-spectacular, django-environ, openai, pypdf, PyYAML, whitenoise, gunicorn, psycopg, pytest(-django).
- Hours spent / incomplete features: _to be filled in_.
