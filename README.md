# Warehouse Management System (API)

Django 6.1 + Django REST Framework 3.18 API for the warehouse management take-home. The primary documentation (overview, design, AI usage, Playwright tests) is in the UI repository: https://github.com/GokulK1999/warehouse-ui

Hosted API: https://warehouse-api-lovat.vercel.app (readiness: `/health/`)

## Requirements

- **Python 3.12** (pinned in `.python-version`)
- SQLite for local runs (built in); PostgreSQL when `DATABASE_URL` is set (hosted)

## Setup

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

export EVAL_ADMIN_USERNAME=demo_admin EVAL_ADMIN_PASSWORD='<choose-one>'
export EVAL_AUDITOR_USERNAME=demo_auditor EVAL_AUDITOR_PASSWORD='<choose-one>'
export EVAL_TECHNICIAN_USERNAME=demo_technician EVAL_TECHNICIAN_PASSWORD='<choose-one>'

python manage.py migrate --noinput
python manage.py seed_demo
python manage.py runserver 127.0.0.1:8000 --noreload
```

`seed_demo` is safe to re-run. It creates or updates the three demo accounts from the `EVAL_*` variables, revoking old sessions when a password changes. It creates the 25 locations and the shuttle only if missing, and adds the 12 back-dated `DEMO-*` pallets that produce the 7-day sample history. It never deletes data, and no destructive reset command exists. `evaluation.json` runs it as the setup command and sets `ready_path` to `/health/`.

## Environment variables

| Variable | Default | Meaning |
|---|---|---|
| `SQLITE_PATH` | `./db.sqlite3` | SQLite database file (local) |
| `DATABASE_URL` | unset | If set, PostgreSQL is used instead of SQLite (hosted) |
| `DJANGO_SECRET_KEY` | insecure development value | Must be set when hosted |
| `DJANGO_DEBUG` | off | `1`/`true` to enable |
| `DJANGO_ALLOWED_HOSTS` | `127.0.0.1,localhost` | Comma-separated |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | UI origins, comma-separated, no trailing slash |
| `EVAL_{ADMIN,AUDITOR,TECHNICIAN}_{USERNAME,PASSWORD}` | none (required by the seed) | Demo credentials, never committed |

See `.env.example`. Values there are placeholders.

## Endpoints

All return JSON and need `Authorization: Token <key>` unless marked public.

| Method and path | Who |
|---|---|
| `GET /health/` | public |
| `POST /api/auth/login/` → `{token, user}` | public |
| `POST /api/auth/logout/`, `GET /api/auth/me/` | any signed-in user |
| `GET /api/locations/` (25 cells with state and pallet) | any signed-in user |
| `GET /api/shuttle/` | any signed-in user |
| `POST /api/pallets/load/` | technician, admin |
| `POST /api/locations/<code>/unload/` | technician, admin |
| `GET /api/dashboard/` | auditor, admin |
| `GET/POST /api/users/`, `PATCH /api/users/<id>/`, `POST /api/users/<id>/password/` | admin |

Errors: 400 invalid input, 401 not signed in, 403 wrong role, 404 not found, 409 state conflict (occupied location, duplicate in-stock pallet number or barcode, already empty).

## Tests

```bash
python manage.py test      # 50 tests
```

## Local vs hosted

| | Local / evaluation | Hosted |
|---|---|---|
| Database | SQLite (`SQLITE_PATH`) | Neon PostgreSQL (`DATABASE_URL`, free tier) |
| Row locking | none (SQLite); correctness comes from partial unique indexes | `select_for_update` plus the same indexes |
| Server | `runserver` | Vercel Python function (Hobby, free) |
| Setup | `migrate` and `seed_demo` via `evaluation.json` | run once from a developer machine against Neon |
| Idle behaviour | none | cold start of a few seconds after idle periods |