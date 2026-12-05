# Briefline

<img src="frontend/public/logo.svg" alt="Briefline" height="48" />

**Project Change Desk for real-estate teams: one approved brief, every team aligned.**

Design uploads a revised project brief → **AI** finds exactly what changed, with evidence from both versions → an authorised **reviewer** approves or rejects each change → **Marketing and Sales** see only approved changes and are alerted in-app. Two independent client organisations (Alpha and Beta) run on **one codebase**, fully isolated from each other.

| | |
|---|---|
| **Live app** | https://briefline.up.railway.app |
| **API** | Served through the app at https://briefline.up.railway.app/api/v1 (for example [`/api/v1/health/ready`](https://briefline.up.railway.app/api/v1/health/ready)); interactive API docs are switched off in production |
| **Source** | https://github.com/NikhilDendeti/Fute-services-assessment |
| **Stack** | Next.js 16 · Django 5 + DRF · PostgreSQL · OpenAI · Railway |
| **Data** | Synthetic only (Cedar Heights and Maple Court are fictional) |

---

## Test accounts

| Account | Email | Password | Organisation | Role |
|---|---|---|---|---|
| Alpha Designer | `designer@alpha.test` | `7UNWk-QJHDC-KbW7N-gRs6H` | Alpha Developments | Designer: uploads briefs, runs AI comparisons |
| Alpha Reviewer | `reviewer@alpha.test` | `7UNWk-QJHDC-KbW7N-gRs6H` | Alpha Developments | Reviewer: approves or rejects changes |
| Alpha Marketing | `marketing@alpha.test` | `7UNWk-QJHDC-KbW7N-gRs6H` | Alpha Developments | Marketing: sees approved changes and alerts |
| Beta Reviewer | `reviewer@beta.test` | `7UNWk-QJHDC-KbW7N-gRs6H` | Beta Estates | Reviewer in a **different** organisation (isolation check) |
| Alpha Org Admin *(extra)* | `orgadmin@alpha.test` | `7UNWk-QJHDC-KbW7N-gRs6H` | Alpha Developments | Settings, members, roles, audit log |

On the sign-in page, **click any demo account card to sign in with one click** (no copy-pasting). The cards are shown when `DEMO_LOGIN_ENABLED=true`; the password stays on the server and only the listed seed accounts can be opened this way. You can also type the email and password above, or run locally (see [Run locally](#run-locally)). A browser holds one session per site, so sign out before switching accounts.

---

## Quick demo (5 minutes)

Sample briefs are in [`backend/seed/sample_data/`](backend/seed/sample_data).

1. **Alpha Designer** → Projects → *Cedar Heights* → upload `alpha_project_a_v1.txt`, then `alpha_project_a_v2.txt` → **Run AI comparison**.
   Expect exactly **3 changes** (facade limestone → terracotta, clubhouse 1,200 → 1,350 sqm, gallery 15 → 22 March 2027) and **no** change for the unchanged apartment mix.
2. **Alpha Reviewer** → Review → approve one change with a comment, reject another with a reason. Try approving with no comment: it is refused (the organisation requires one).
3. **Alpha Marketing** → the bell shows an alert for the approved change; **Approved** lists only approved items; the review queue is not available.
4. **Beta Reviewer** → only *Maple Court* is visible. Opening an Alpha project URL shows "Project not found", and the API returns **404**.
5. **Non-reviewer approval** (Designer or Marketing) → **403**.
6. **Alpha Org Admin** → Admin → Audit log shows the whole story (uploads, comparison, decisions, sign-ins).

The public landing page (`/`) also has an in-browser interactive demo that needs no sign-in.

---

## How the brief is covered

| Brief requirement | Where it is implemented |
|---|---|
| Two organisations, one reusable codebase | `Organisation` + `org` on every tenant table; onboarding by config file: `manage.py onboard_org seed/orgs/beta.yaml` |
| Seeded accounts, working login | `seed/orgs/*.yaml`, `bootstrap_demo` / `reset_demo`; session login in `apps/accounts` |
| Users only access their own organisation | `Model.objects.for_org(org)`; org derived from the user's `Membership`; cross-org objects return **404** |
| Permissions enforced on the server | DRF `HasOrgPermission`, deny-by-default, permission **codes** (not role names) |
| Upload TXT / text PDF, keep versions, uploader, timestamp | `DocumentVersion` is immutable; numbered per project; a new upload never overwrites |
| OpenAI structured summary: old/new, evidence from both versions, department, action, uncertainty labelled | `changes/ai/` strict JSON schema; `evidence_old/new`, `ChangeImpact`, `is_inferred`, `evidence_verified` |
| Pending-review screen, approve/reject with comment, decision history | `/review`, `/changes/[id]`; append-only `Decision` table |
| Only approved changes become current and appear in the feed | Current state = baseline V1 + **approved** changes only; `/feed` |
| In-app alerts for affected departments | `Alert` rows created in the approval transaction (see [Notifications](#notifications-and-time)) |
| Invalid files, missing data, AI timeouts handled; pending state preserved; retry | Clear 422 errors; failed comparison keeps versions, writes **no partial changes**; `POST /comparisons/{id}/retry` |
| Credentials in environment variables | `django-environ`; nothing secret in the repo; refuses to start in production with the default key |
| Config for name, branding, approval settings | `OrganisationSettings` (display name, colour, comment-required, self-approval ban, required approvals, limits, timezone) |
| One test for access control, one for workflow / AI parsing | `tests/test_access_control.py`, `tests/test_workflow.py`, `tests/test_ai_and_files.py` (134 tests in total) |
| Cloud deployment | Railway (frontend + backend + PostgreSQL): [`docs/DEPLOY_RAILWAY.md`](docs/DEPLOY_RAILWAY.md) |
| README: setup, env var names, architecture sketch, schema, tests, limitations, AI usage and cost | This file |

---

## Architecture

```
Browser ──► Next.js (UI + /api proxy) ──► Django REST API ──► PostgreSQL
                                              │
                                              └──► OpenAI (server-side only; key in env)
```

The browser only talks to the Next.js origin, so the session and CSRF cookies are same-origin (no CORS, no cross-site cookie settings).

| Django app | Responsibility |
|---|---|
| `accounts` | Global `User` (email login), sessions, `/me`, login lockout |
| `tenancy` | `Organisation`, `OrganisationSettings`, `Department` |
| `rbac` | `Permission`, `Role`, `RolePermission`, `Membership` (user ↔ org ↔ role ↔ department) |
| `projects` | `Project`, immutable `DocumentVersion`, `VersionFact`, file parsing, current state |
| `changes` | `Comparison`, `AIRun`, `Change`, `ChangeImpact`, `Decision`; AI client, validators, compare and review services |
| `alerts` | Per-recipient in-app `Alert`; subscribes to the `changes` domain signals (`receivers.py`, `notify.py`) |
| `audit` | Append-only `AuditLog` |

### Data model

```
Organisation 1─1 OrganisationSettings
     ├─* Department
     ├─* Membership *─1 User         (a user can belong to many organisations)
     │        └─1 Role *─* Permission
     └─* Project 1─* DocumentVersion 1─* VersionFact
              └─* Comparison ─(from, to)→ DocumentVersion
                     ├─* AIRun            (one row per AI call: tokens, latency, errors)
                     └─* Change 1─* ChangeImpact ─1 Department
                            ├─* Decision  (append-only history)
                            └─* Alert ─1 Membership (recipient)
```

Migrations live in `backend/apps/*/migrations`. Every tenant table inherits from `TenantModel` (`org` foreign key, scoped manager).

### Key design decisions
- **Tenancy:** shared database and schema, `org` on every row. The organisation always comes from the caller's membership, never from request input (`X-Org-Slug` is accepted only if the user is a member).
- **RBAC as data:** code checks permission codes such as `change.review`. Organisations can define custom roles; a role manager cannot grant permissions they do not hold.
- **Approval cannot be bypassed:** the only code path that sets `approved` is `changes/services/review.py::decide_change` (transaction + row lock, status check, self-approval policy, append-only decision history). Four simultaneous approvals produce one `200`, three `409`s and exactly one decision row.
- **"Current" state is derived:** baseline facts from V1 overlaid with approved changes only, so there is nothing to keep in sync.
- **Onboarding without code:** a new organisation is a YAML file and one idempotent command. 100 organisations are 100 rows on the same schema.

---

## AI integration

1. Both brief texts go to OpenAI (`gpt-4o-mini` by default, `OPENAI_MODEL`) with a strict JSON schema: each change has old/new value, a quote from each version, affected departments with a suggested action, and an *inferred* flag.
2. **The output is never trusted.** It is validated against the schema, then checked against the documents:

   | Situation | What happens |
   |---|---|
   | Old and new value identical, or the documents contradict it | change **dropped** |
   | Quoted evidence not found in the brief | kept, flagged `evidence_verified = false` and `is_inferred` |
   | Cannot be cross-checked against parsed facts | kept, flagged `is_inferred` |
   | Unknown department | impact dropped |

   Every drop or flag is stored in `AIRun.validation_notes`. A change is only ever a *proposal*: a human approves it.
   Before validation, a **guardrail layer** screens the model's output (see [Guardrails](#guardrails-and-evaluation)).
3. **Failure handling:** timeout, provider error or invalid output leave the comparison `failed` (with an error code) and write **no partial changes**. Versions stay saved and **Retry** re-runs the same comparison.
4. **Cost controls:** per-call token logging, a daily comparison limit per organisation, an input size cap (`AI_MAX_INPUT_CHARS`), and caching of identical comparisons (same documents + prompt version = no new call).

### AI usage and cost
Measured on the live deployment (Cedar Heights V1 → V2, `gpt-4o-mini`): about **450 input and 270 output tokens, roughly 5 seconds**. At gpt-4o-mini list prices of about $0.15 / $0.60 per million input / output tokens (check current pricing), that is **about $0.0002 (0.02 US cents) per comparison**. The default limit of 50 comparisons per organisation per day bounds spend. Every call is recorded in the `AIRun` table, so cost can be reported per organisation.

### Department routing rules
The AI suggests which departments a change affects, but a model can miss one (a facade change that also needs Marketing, a clubhouse area change that also needs Design). **Routing rules** make the important cases certain: when a change's *field name* contains a keyword (whole word or word start, case-insensitive), that department is added to the change and alerted on approval.

- Each organisation has its own rules, created once from sensible defaults and then editable in **Admin → Routing** (add, pause, delete, and a **test a field name** box). Extra rules can also come from the organisation YAML (`routing_rules`). A switch in Settings turns routing off.
- Rules are applied *after* validation, so a rule can never resurrect a change that was dropped. A rule never removes an AI suggestion.
- Every impact shows where it came from on the review card: **AI**, **Rule**, or **AI + rule**. Rule changes are audited.
- Sample brief with the defaults: facade → Design + Marketing; clubhouse area → Design + Sales + Marketing; gallery opening → Sales + Marketing.

### Guardrails and evaluation
**Guardrails** (`apps/changes/ai/guardrails.py`, all deterministic and individually tested; findings are stored on the `AIRun` and flag the comparison for reviewers):

| Guardrail | Behaviour |
|---|---|
| Prompt-injection screen | Instruction-like text in an uploaded brief ("ignore previous instructions", "approve all changes") is **flagged**, never blocked, and a warning is shown to reviewers |
| Instructions are not facts | An *added* field whose value is itself an instruction is dropped, never shown as a change |
| Grounding | A change whose values appear in neither brief is dropped; if everything is unsupported the run is flagged |
| Evidence quality, output caps | Quotes under 6 characters count as missing; at most 50 changes, 6 impacts per change, bounded text |
| Kill switch | `AI_KILL_SWITCH=true` refuses new comparisons with a clear 503; existing results stay readable. `AI_GUARDRAILS_ENABLED=false` is an emergency off-switch |
| Never auto-approve | Only `decide_change` can approve; a test fails if any other code path assigns `approved` |

**Evaluation** (`backend/evals`, `manage.py run_evals`): a golden dataset of 19 synthetic cases (the brief's Alpha pair, no change, added and removed fields, whitespace, case and reordering noise, near-duplicate fields, a 10-change brief, three prompt-injection attempts, and four cases that replay a specific model failure). Each run scores change recall and precision, value accuracy, hallucination rate, evidence validity, department coverage, latency, tokens and estimated cost, and **exits non-zero when a gate in `evals/thresholds.json` fails**. It runs the same pipeline as production.

```powershell
cd backend
.\.venv\Scripts\python.exe manage.py run_evals --provider fake --rules          # offline, no key
.\.venv\Scripts\python.exe manage.py run_evals --provider openai --runs 3 --rules   # live model, uses OPENAI_API_KEY
```

| Offline pipeline run | Recall | Precision | Hallucination | Dept. coverage | Injection cases clean |
|---|---|---|---|---|---|
| Before (validators only) | 100% | 91.2% | 8.8% | 72.5% | 1/3 |
| After (guardrails + routing rules) | 100% | 100% | 0% | 100% | 3/3 |

Reports: [`baseline_fake_raw.md`](backend/evals/reports/baseline_fake_raw.md) and [`fake_v3_guardrails_rules.md`](backend/evals/reports/fake_v3_guardrails_rules.md). **Honest scope:** the offline provider is a deterministic rule-based stand-in, so this table proves the guardrails, validators and routing rules, not the language model itself; the cases that replay model failures are simulations of known failure modes. **Live result:** `run_evals --provider openai --runs 3 --rules` was run on the deployed backend (`gpt-4o-mini`, prompt v3, guardrails and routing on): **every gate in `thresholds.json` passed**, and in the first run all 19 cases passed, including the three prompt-injection cases and 100% department coverage. The full live report is not committed (it was produced inside the Railway container); re-run the command to reproduce it. Because routing rules guarantee department coverage regardless of what the model says, that metric is partly deterministic. The dataset is small and synthetic, so treat the numbers as directional.

---

## Security and access control

- **Isolation and permissions:** every tenant query is organisation-scoped (cross-org objects return 404); permissions are checked on the server and deny by default.
- **Authentication:** session cookies (`Secure`, `HttpOnly`, `SameSite=Lax`), CSRF enforced, session rotated on login, identical errors for known and unknown emails. Passwords set by admins must be at least 10 characters, not common, not all digits, and must not contain or resemble the person's name or email; failures return a clear 400 with the reasons.
- **Brute-force protection:** database-backed lockout per account (5 failures in 15 minutes), shared across workers. It does not trust `X-Forwarded-For` by default, so spoofing that header cannot bypass it. Covered by tests.
- **Audit trail:** uploads, comparisons, decisions, role and member changes, sign-ins, failed sign-ins and lockouts are recorded per organisation.
- **Hardening:** Django admin and API docs are not mounted in production; exact `ALLOWED_HOSTS`; HSTS; the frontend sends a Content-Security-Policy (`frame-ancestors 'none'`), `X-Frame-Options`, `nosniff`, `Referrer-Policy` and `Permissions-Policy`.
- **Secrets:** environment variables only.
- **Dependencies:** `npm audit` and `pip-audit` reported no known vulnerabilities when last run.
- **Not built (would do before an enterprise release):** MFA, password reset, session idle timeout, nonce-based CSP (the current CSP allows inline scripts for Next.js hydration), invitation-with-consent for adding existing users, PDF page and time limits, audit-log export, and an external penetration test.

---

## Notifications and time

All alerts are in-app, per recipient, and always within one organisation.

| Event | Who is notified |
|---|---|
| A comparison produces changes | Everyone with the review permission, except the person who ran it |
| A change is finally approved or rejected | The person who ran the comparison, with the reviewer's comment (no duplicate if they already get a department alert) |
| A change is approved | Every member of each affected department |

- **Implementation (event-driven, decoupled):** the `changes` services publish explicit domain signals, `comparison_completed` and `change_finalised` (`apps/changes/signals.py`). The `alerts` app subscribes in `apps/alerts/receivers.py` and builds the alerts (`apps/alerts/notify.py`). `changes` never imports `alerts`, so another channel (email, Slack, webhook) is just one more receiver. Signals are sent synchronously with `.send()` inside the action's transaction, so a failing subscriber rolls the action back. They are published by the service layer, not by model `post_save`, so receivers get the business context (who decided, their comment, whether the outcome is final).
- **Delivery:** each alert is written in the **same database transaction** as the action that causes it, so it is never missing and never orphaned. Browsers poll every 10 seconds while the tab is visible and refresh immediately when it regains focus; the dashboard, alerts page and review queue refresh their data when the bell sees something new. Verified with two simultaneous sessions: alerts appeared within 3–4 seconds with no page reload.
- **Time:** all timestamps are stored in **UTC**. Each organisation has a timezone (default **Asia/Kolkata**, shown as "IST", editable in Admin → Settings); every time in the app is displayed in it, and the daily AI limit resets at that timezone's midnight.

---

## API summary (`/api/v1`)

`auth/{csrf,session,login,logout}` · `me` · `org`, `org/settings`, `org/departments`, `org/members`, `org/roles`, `org/permissions`, `org/routing-rules`, `org/routing-preview` · `projects`, `projects/{id}/versions`, `projects/{id}/comparisons`, `projects/{id}/current-state`, `versions/{id}` · `comparisons/{id}`, `…/retry`, `…/runs` · `changes`, `changes/{id}`, `changes/{id}/approve|reject|decisions` · `feed` · `alerts`, `alerts/unread-count`, `alerts/{id}/read`, `alerts/read-all` · `audit-logs` · `health`, `health/ready`.

- Errors use `{"error": {"code", "message", "details"}}`. A failed AI run is a stored, retryable comparison (`status: "failed"` with an `error_code`).
- Session auth uses CSRF: send `X-CSRFToken` (from the `csrftoken` cookie) on unsafe requests.
- Interactive docs: `/api/v1/docs` locally (`ENABLE_API_DOCS=true` to expose them elsewhere).

---

## Run locally

**Backend** (terminal 1):
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
copy .env.example .env            # set SECRET_KEY; AI_PROVIDER=fake needs no API key
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py reset_demo --password <choose-a-password>
.\.venv\Scripts\python.exe manage.py runserver
```
In `backend/.env`, set `CSRF_TRUSTED_ORIGINS=http://localhost:3000`. For the real AI set `AI_PROVIDER=openai` and `OPENAI_API_KEY`. PostgreSQL: set `DATABASE_URL` (see `docker-compose.yml`); SQLite is the zero-setup fallback.

**Frontend** (terminal 2):
```powershell
cd frontend
npm install
npm run dev                       # http://localhost:3000
```

### Environment variables

| Variable | Where | Purpose |
|---|---|---|
| `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `COOKIE_SECURE`, `BEHIND_PROXY` | backend | Django and proxy settings |
| `DATABASE_URL` | backend | PostgreSQL (SQLite if unset) |
| `AI_PROVIDER`, `OPENAI_API_KEY`, `OPENAI_MODEL`, `AI_TIMEOUT_SECONDS`, `AI_MAX_ATTEMPTS`, `AI_MAX_INPUT_CHARS` | backend | AI integration (`AI_PROVIDER=fake` runs offline) |
| `AI_KILL_SWITCH`, `AI_GUARDRAILS_ENABLED` | backend | Emergency controls: stop all new AI comparisons (503) / switch the guardrail layer off (default on) |
| `BOOTSTRAP_DEMO`, `DEMO_PASSWORD` | backend | Seed the demo organisations and users on start (idempotent, never deletes data) |
| `DEMO_LOGIN_ENABLED` | backend | `true` shows one-click demo accounts on the sign-in page (needs `DEMO_PASSWORD`; off by default; turn off after the review) |
| `ENABLE_ADMIN`, `ENABLE_API_DOCS`, `LOGIN_MAX_FAILURES_PER_EMAIL`, `LOGIN_LOCKOUT_SECONDS`, `TRUSTED_PROXY_COUNT`, `HSTS_SECONDS` | backend | Security options |
| `BACKEND_URL` | frontend | Where Next.js proxies `/api/*` (read at **build** time) |

Full list with defaults: [`backend/.env.example`](backend/.env.example) and [`docs/DEPLOY_RAILWAY.md`](docs/DEPLOY_RAILWAY.md).

### Tests
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest
```
**134 tests**: `test_access_control` (isolation and roles), `test_workflow` (end-to-end review flow), `test_ai_and_files` (AI validation, timeout and retry, bad files, quota), `test_guardrails` (every guardrail, injection and benign corpora, kill switch, no auto-approval), `test_routing` and `test_routing_api` (matching, isolation, defaults, admin API, alerts), `test_evals` (harness and gates), `test_rbac_admin` (roles, members, onboarding), `test_security` (lockout, hidden admin, proxy handling), `test_notifications` (who is told what), `test_signals` (decoupling, event payloads, atomic rollback), `test_timezone`, `test_hardening_fixes`. The AI is faked in tests. `TEST_DATABASE_URL=postgres://...` runs the suite on PostgreSQL.

### Onboard an organisation (no code change)
```powershell
.\.venv\Scripts\python.exe manage.py onboard_org seed\orgs\beta.yaml
```
Idempotent: it creates the organisation, its departments, people and projects from a YAML file.

### Deployment
Railway: three services (frontend, backend, PostgreSQL), built from this repository. Backend root directory `backend` (Docker), frontend root directory `frontend`. Step-by-step guide, variables and troubleshooting: [`docs/DEPLOY_RAILWAY.md`](docs/DEPLOY_RAILWAY.md).

---

## Repository layout

```
backend/                Django project
  apps/                 accounts · tenancy · rbac · projects · changes · alerts · audit · api · core
  seed/                 orgs/*.yaml and sample_data/*.txt (synthetic briefs)
  evals/                golden dataset, thresholds and reports for run_evals
  tests/                pytest suite
  Dockerfile, railway.json
frontend/               Next.js app
  app/                  landing page, login, dashboard, projects, review, feed, alerts, admin
  components/ lib/      UI components, API client, auth, time formatting
docs/DEPLOY_RAILWAY.md  deployment guide
docker-compose.yml      local PostgreSQL
```

## Tech stack and third-party libraries

| Area | Libraries |
|---|---|
| Backend | Django, Django REST Framework, drf-spectacular, django-environ, openai, pypdf, PyYAML, psycopg, whitenoise, gunicorn, tzdata |
| Backend tests | pytest, pytest-django |
| Frontend | Next.js, React, TypeScript, Tailwind CSS |
| Platform | Railway (hosting, PostgreSQL), OpenAI API |

The UI design language (paper / ink / red palette, serif display type, square corners) takes its cues from the FUTÉ website; no FUTÉ images, logos or client names are used.

---

## Known limitations

- Comparisons run synchronously inside the request (timeout `AI_TIMEOUT_SECONDS`); move `execute()` to a worker for production.
- Comparisons are between two chosen versions; a later version is not diffed against the *approved* state.
- Baseline/current state relies on simple `Key: value.` parsing of documents.
- OpenAPI schema generates but several `APIView`s lack serializer annotations (warnings).
- Automated tests run on SQLite for speed; the deployed app runs on PostgreSQL (Railway). `TEST_DATABASE_URL` runs the suite on PostgreSQL.
- Notifications are delivered by polling (about 10 seconds), not push.
- Routing rules match keywords in the field name only; they do not understand synonyms. The injection screen is pattern-based, so a novel phrasing can slip past it (it is a flag for humans, not a wall; nothing is ever auto-approved).
- The evaluation dataset is small and synthetic (19 cases); the committed reports use the offline provider, and the live run's report was not saved to the repository.
