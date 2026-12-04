# Deploying to Railway (backend + frontend + PostgreSQL)

Three services in one Railway project, all built from this GitHub repo:

```
Browser ──► frontend (Next.js) ──/api proxy──► backend (Django, Docker) ──► Postgres
                                                    └──► OpenAI (server-side only)
```

The browser only talks to the **frontend** domain, so session and CSRF cookies are same-origin.

## 0. Before you start
- Push the repo to GitHub (done: `NikhilDendeti/Fute-services-assessment`).
- Have the **restricted OpenAI key** from HR (or deploy with `AI_PROVIDER=fake` and say so; the brief treats an unverified AI key as a blocker you must state).
- Pick a demo password (>= 10 characters). It is only used for the seeded demo users.

## 1. Create the project and database
1. Railway dashboard → **New Project** → **Deploy from GitHub repo** → pick this repo. (This first service becomes the backend; you can cancel its first deploy, we configure it next.)
2. In the project: **+ New** → **Database** → **Add PostgreSQL**.

## 2. Backend service
Service **Settings**:
| Setting | Value |
|---|---|
| Name | `backend` (the variable references below use this name) |
| Root Directory | `backend` (**required**: the Docker build context is the `backend/` folder; it contains everything the image needs, including `seed/`) |
| Config as code | automatic: `backend/railway.json` selects the `Dockerfile` and the health check |
| Networking | **Generate Domain** (public) |

**Variables** (use the "Add Reference" picker for the `${{...}}` ones):
```
SECRET_KEY            = <long random string>
DEBUG                 = false
BEHIND_PROXY          = true
COOKIE_SECURE         = true
DATABASE_URL          = ${{Postgres.DATABASE_URL}}
CSRF_TRUSTED_ORIGINS  = https://${{frontend.RAILWAY_PUBLIC_DOMAIN}}
AI_PROVIDER           = openai
OPENAI_API_KEY        = <restricted key from HR>
OPENAI_MODEL          = gpt-4o-mini
BOOTSTRAP_DEMO        = true
DEMO_PASSWORD         = <demo password, >= 10 chars>
```
Generate a secret key locally:
```powershell
python -c "import secrets; print(secrets.token_urlsafe(50))"
```
`ALLOWED_HOSTS` is extended automatically for `*.railway.app` and Railway's health checker. Add your own domain in `ALLOWED_HOSTS` only if you attach a custom one.

On every start the container runs: `migrate` → `seed_rbac` → (`bootstrap_demo` if `BOOTSTRAP_DEMO=true`) → `gunicorn`. `bootstrap_demo` is idempotent and **never deletes data**, so redeploys are safe.

Check: open `https://<backend-domain>/api/v1/health/ready` → `{"status":"ready"}`.

## 3. Frontend service
1. **+ New** → **GitHub Repo** → same repo.
2. Settings:
| Setting | Value |
|---|---|
| Name | `frontend` |
| Root Directory | `frontend` |
| Config as code | automatic: `frontend/railway.json` sets the start command and health check |
| Networking | **Generate Domain** (public) |
3. Variables:
```
BACKEND_URL = https://${{backend.RAILWAY_PUBLIC_DOMAIN}}
```
   **Set this before the first build.** Next.js bakes rewrites in at build time, so changing `BACKEND_URL` later needs a **redeploy** of the frontend.
4. Deploy. Build = `npm ci` + `next build`; start = `next start -H 0.0.0.0 -p $PORT`.

Because `backend` references `frontend`'s domain (CSRF origins) and `frontend` references `backend`'s domain, create both services and generate both domains first, then redeploy each once so the references resolve.

## 4. Verify
1. `https://<frontend-domain>/` shows the landing page; **Try the demo** works without sign-in.
2. Sign in as `designer@alpha.test` with `DEMO_PASSWORD`.
3. Upload `backend/seed/sample_data/alpha_project_a_v1.txt` and `..._v2.txt`, run the comparison (real OpenAI if configured), then sign in as `reviewer@alpha.test` and approve a change.
4. As `reviewer@beta.test`, open an Alpha project URL → "Project not found".
5. Backend logs (Railway → backend → Deployments → View logs) should show 200s for `/api/v1/...`.

Demo accounts (created by `bootstrap_demo`): `designer@alpha.test`, `reviewer@alpha.test`, `marketing@alpha.test`, `orgadmin@alpha.test`, `reviewer@beta.test`. Share the password securely; it is never in the repo.

## 5. Troubleshooting
| Symptom | Cause / fix |
|---|---|
| Docker build fails with `"/sample_data": not found` (or `backend/...` not found) | The backend service's **Root Directory** is not `backend`. Set it to `backend` (Settings → Source → Root Directory) and redeploy. The `Dockerfile` assumes the build context is the `backend/` folder. |
| Health check fails, logs show `DisallowedHost` | `RAILWAY_ENVIRONMENT` is set by Railway so this is handled; if you use a custom domain add it to `ALLOWED_HOSTS`. |
| Login works but other actions return **403 CSRF** | `CSRF_TRUSTED_ORIGINS` must be exactly `https://<frontend-domain>` (scheme included, no trailing slash). |
| Frontend `/api/...` returns 500/502 | `BACKEND_URL` was empty or wrong at **build** time. Fix it and redeploy the frontend. |
| Container exits with `Set a real SECRET_KEY` | `BEHIND_PROXY=true` and no `SECRET_KEY` set. Add it. |
| `bootstrap_demo` says to set `DEMO_PASSWORD` | Add `DEMO_PASSWORD` (>= 10 chars) or set `BOOTSTRAP_DEMO=false`. |
| Comparison shows "AI service is unavailable" | Missing/invalid `OPENAI_API_KEY`, or the key cannot use `OPENAI_MODEL`. Check the AI run log in the app (Admin → Audit) and the backend logs. |
| Comparison "took too long" | Raise `AI_TIMEOUT_SECONDS` (default 30). Gunicorn's worker timeout is 90 s. |

## 6. Costs and limits
- Railway bills by usage; three small services plus Postgres is modest, but check your plan's current limits.
- AI cost is bounded by `daily_ai_limit` per organisation (Admin → Settings), `AI_MAX_INPUT_CHARS`, result caching, and per-call token logging.

## 7. Rotating or resetting
- **Rotate secrets:** change the variable and redeploy. Changing `SECRET_KEY` signs everyone out.
- **Reset the demo:** run `python manage.py reset_demo --password <pw>` from a one-off shell (`railway run` / the service shell). This **wipes all data**, so do not run it on anything you care about.
