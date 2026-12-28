# Zicon API

The backend for **Zicon**, a live crypto charting terminal. It handles accounts, saved layouts and drawings, price history, the admin tools and the contact form. Live prices do not pass through this API: they go from the service straight to the browser.

Zicon is three repositories that run side by side:

| Repo | What it does |
|---|---|
| **ZICON-API** (this one) | Django REST API, Celery jobs, database setup |
| [ZICON-SERVICE](https://github.com/varmaManish/ZICON-SERVICE) | Ingestor (Binance to Redis and Postgres) and the live WebSocket gateway |
| [ZICON-WEB](https://github.com/varmaManish/ZICON-WEB) | Angular web app |

## What you need

- Python 3.11 or newer
- Docker Desktop (runs Postgres 16 and Redis)

## Ports

| Port | Used by |
|---|---|
| 5440 | Postgres (Docker) |
| 6390 | Redis (Docker) |
| 8300 | this API |

## Setup

```powershell
# 1. Start Postgres and Redis
docker compose -f dev\compose.yml up -d --wait

# 2. Python packages
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 3. Settings: copy the example and fill in your own values
copy .env.example .env
```

Then, in this order:

```powershell
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py setup_db_roles
.\.venv\Scripts\python.exe manage.py ensure_admin --email you@example.com --password "choose-a-strong-password"
.\.venv\Scripts\python.exe manage.py seed_symbols
```

- `setup_db_roles` creates the restricted database user the service uses.
- `ensure_admin` creates (or updates) the admin login. Use your own password. Do not reuse one from a document.
- `ensure_user --email ... --password ...` creates an ordinary account the same way.
- `seed_symbols` adds BTCUSDT and ETHUSDT. Pass more tickers to add others, for example `seed_symbols SOLUSDT`.
- Every command is safe to run again.

## Run

```powershell
.\.venv\Scripts\python.exe manage.py runserver 8300
.\.venv\Scripts\python.exe -m celery -A config worker -l info -P solo
.\.venv\Scripts\python.exe -m celery -A config beat -l info
```

The worker and beat run the cleanup job that removes old candles every 15 minutes and other background tasks.

Useful addresses once it runs:

- `http://localhost:8300/healthz` is the health check
- `http://localhost:8300/api/docs/` is the interactive API documentation
- `http://localhost:8300/django-admin/` is Django's own admin

## What it provides

Routes live under `/api/v1/`:

- `auth/`: sign up, sign in, token refresh, email verification, password reset
- `me/`: the signed-in user's profile and plan limits
- `contact/`: the public contact form (rate limited)
- layouts, drawings, watchlists: saved per account, with limits that depend on the plan (Free or Pro)
- `candles/`, `symbols/`: price history and symbol quotes
- `admin/`: system health, symbols, users and plans, contact inbox, audit log, purge

Each account's private data lives in its own database schema.

## Settings

Set these in `.env` (see `.env.example`):

| Setting | Purpose |
|---|---|
| `SECRET_KEY` | Django secret key. Use a long random value |
| `DEBUG` | `True` for local work, `False` anywhere public |
| `DATABASE_URL`, `REDIS_URL` | Postgres and Redis connections |
| `WS_GATEWAY_URL` | Address of the live gateway |
| `AUTO_VERIFY_EMAIL` | Dev convenience. Set `False` once real email is configured |
| `FRONTEND_URL` | Address of the web app, used in emails |
| `CORS_ALLOWED_ORIGINS` | Web app addresses allowed to call the API |
| `CONTACT_RATE` | Contact form limit, default `5/hour` |

## History window

`contracts/retention.json` sets how long candles are kept (24 hours). The service reads its own copy of this file. **Keep the two files identical**, or cleanup and backfill will disagree.

## Notes

- Never commit `.env`. It is in `.gitignore`.
- Market data comes from Binance and may be delayed. Nothing here is financial advice.
