# ExpenseFlow

ExpenseFlow is a multi-user personal finance and expense-sharing application. It is a modular monolith built with Python, FastAPI, PostgreSQL, SQLAlchemy 2.x, Alembic, Celery + Redis, and FastAPI WebSockets.

This repository currently implements authentication, categories, transactions/search, available funds, budgets, and budget-threshold notifications. Analytics and shared expenses are not yet implemented.

---

## Tech stack

**Backend**
- Python 3.11+ (tested on 3.13)
- FastAPI 0.128+
- SQLAlchemy 2.0.x + Alembic
- PostgreSQL 14+ (SQLite supported for local dev/tests)
- python-jose (JWT), passlib + bcrypt (password hashing)
- python-dotenv (env loading)
- httpx (Google OAuth token verification)
- Celery + Redis (broker/result backend) — wired, used in later slices
- Pytest + HTTPX (tests)

**Frontend**
- Vanilla HTML / CSS / JavaScript (no React/Vue/Svelte)
- Google Identity Services (Google Sign-In button)
- Served as static files (no build step)

---

## Project structure

```
Expense manager/
├── app/
│   ├── api/          # FastAPI routers + dependencies
│   │   ├── auth.py   # /auth/register, /auth/login, /auth/google
│   │   ├── users.py  # /users/me (GET, PATCH)
│   │   └── deps.py   # get_current_user dependency
│   ├── auth/         # Auth module (schemas, service, repository, security)
│   ├── core/         # logging, config (dev mode by default)
│   ├── models/       # SQLAlchemy models (User, AuthIdentity, PasswordResetToken)
│   ├── users/        # Users module (schemas, service, repository)
│   ├── database.py   # DB engine + session factory
│   └── main.py       # FastAPI app entry point
├── alembic/          # Database migrations
├── frontend/         # Vanilla HTML/CSS/JS frontend
│   ├── index.html
│   ├── css/styles.css
│   └── js/{api,auth,login}.js
├── tests/            # Pytest test suite
├── .env              # Your secrets (NOT committed)
├── .env.example      # Template for .env
├── requirement.txt   # Pinned dependencies
└── readme.md
```

---

## Prerequisites

1. **Python 3.11+** with `pip`
2. **PostgreSQL 14+** (or use SQLite for quick local dev)
3. **Redis** (for Celery — required only when running background workers; optional for Slice 1)
4. A **Google Cloud OAuth 2.0 Client ID** (for Google Sign-In) — https://console.cloud.google.com/apis/credentials

---

## Setup

### 1. Create virtual environment & install dependencies

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirement.txt
```

### 2. Configure environment

Copy the template and fill in real values:

```bash
cp .env.example .env
```

Edit `.env`:

| Variable | Description | Example |
|---|---|---|
| `DATABASE_URL` | PostgreSQL connection string (or `sqlite:///./test.db` for dev) | `postgresql+psycopg://user:pass@localhost:5432/expense_tracker` |
| `SECRET_KEY` | JWT signing key (min 32 chars) | generate with `python -c "import secrets; print(secrets.token_urlsafe(32))"` |
| `ALGORITHM` | JWT algorithm | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Token lifetime | `10080` (7 days) |
| `GOOGLE_CLIENT_ID` | Google OAuth client ID | `...apps.googleusercontent.com` |
| `GOOGLE_CLIENT_SECRET` | Google OAuth client secret | `GOCSPX-...` |
| `FRONTEND_URL` | CORS allowed origin | `http://localhost:5173` |
| `CELERY_BROKER_URL` | Redis broker URL | `redis://localhost:6379/0` |
| `CELERY_RESULT_BACKEND` | Redis result backend | `redis://localhost:6379/0` |
| `EMAIL_ENABLED` | Enable notification email delivery | `false` |
| `SMTP_HOST` / `SMTP_PORT` | SMTP server | `smtp.gmail.com` / `587` |
| `SMTP_USER` / `SMTP_PASSWORD` | SMTP credentials | app-specific credentials |
| `SMTP_FROM_EMAIL` | Sender address | `noreply@expenseflow.app` |
| `ENV` | `development` / `production` | `development` |
| `LOG_LEVEL` | Logging level | `DEBUG` |

> **Never commit `.env`.** It is gitignored. Commit only `.env.example` with placeholder values.

### 3. Database setup

**PostgreSQL:**
```sql
CREATE DATABASE expense_tracker;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
```

Run migrations:
```bash
alembic upgrade head
```

### 4. Google OAuth setup (for Google Sign-In)

1. Go to Google Cloud Console → APIs & Services → Credentials.
2. Create an OAuth 2.0 Client ID (Web application).
3. Add authorized JavaScript origin: `http://localhost:5173`
4. (Optional) Add authorized redirect URI: `http://localhost:5173/auth/google/callback`
5. Copy the Client ID into `.env` (`GOOGLE_CLIENT_ID`) and into `frontend/js/auth.js` (`clientId`).

> The current frontend uses Google Identity Services (popup/one-tap flow), so no redirect URL is strictly required. The redirect URI above is only needed if you switch to the traditional authorization-code flow.

---

## Running the application

### One command (Overmind + Makefile)

Install Overmind once (macOS):

```bash
brew install overmind
```

Start Redis, backend, frontend, Celery Worker, and Celery Beat together:

```bash
make dev
```

- Frontend: `http://localhost:5173`
- API: `http://localhost:8000`
- Combined logs from all processes appear in one terminal with process prefixes and timestamps.
- Press `Ctrl+C` to stop the app processes. Redis stays running.

Useful commands:

```bash
make start              # run all processes in the background
make logs               # follow combined logs from the background instance
make status             # show process statuses
make stop               # stop Overmind processes and Redis
make restart-backend    # restart one process (backend, frontend, worker, beat)
make connect-backend    # attach to one process (detach with Ctrl+B then D)
make migrate            # run alembic upgrade head
make test               # run pytest
```

The Makefile adds `venv/bin` to `PATH`, so activate the virtualenv first only if it lives somewhere else.

### Backend
```bash
uvicorn app.main:app --reload --port 8000
```
- API base URL: `http://localhost:8000/api/v1`
- Health check: `http://localhost:8000/health`
- Interactive docs: `http://localhost:8000/docs`

### Frontend
Serve the static files:
```bash
cd frontend
python -m http.server 5173
```
Then open `http://localhost:5173`.

### Redis, Celery worker and Beat (notifications/email)
Start Redis:
```bash
docker compose up -d redis
```

Run the worker and scheduler as separate processes:
```bash
celery -A app.background.celery_app:celery_app worker --loglevel=info
celery -A app.background.celery_app:celery_app beat --loglevel=info
```

Set `EMAIL_ENABLED=true` and configure SMTP variables to send notification emails. Without a recipient email or with email disabled, notifications remain available in-app with `delivery_status = skipped`.

---

## API endpoints (Slice 1)

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/v1/auth/register` | Register with email/password |
| `POST` | `/api/v1/auth/login` | Login with email/password (OAuth2 form) |
| `POST` | `/api/v1/auth/google` | Sign in with Google (ID token) |
| `GET` | `/api/v1/users/me` | Get current user profile (requires Bearer token) |
| `PATCH` | `/api/v1/users/me` | Update current user profile (requires Bearer token) |

Authentication uses JWT Bearer tokens. Include `Authorization: Bearer <token>` in protected requests.

---

## Features implemented (Slice 1)

- **User registration** with email + password (bcrypt hashing)
- **User login** with email + password → JWT access token (7-day default expiry)
- **Google Sign-In** — server-side ID token verification via Google's tokeninfo endpoint; atomic user creation/linking through `AuthIdentity`
- **User profile** — view and partially update display name, phone, currency, theme
- **JWT authentication** — `get_current_user` dependency extracts user from Bearer token
- **Password reset token model** — schema/migration ready (flow to be wired in a later slice)
- **Logging system** — dev mode by default, console + rotating file handlers, environment-aware levels
- **Frontend** — vanilla HTML/CSS/JS login, register, Google Sign-In button, dashboard with profile display, logout
- **Database migrations** — Alembic migration for `users`, `auth_identities`, `password_reset_tokens` tables

---

## Testing

```bash
pytest tests/ -q
```

Tests use an in-memory SQLite database (configured in `tests/conftest.py`). Covers:
- Registration (happy path, duplicate email)
- Login (valid/invalid credentials)
- Protected profile endpoint (authenticated vs unauthenticated)
- Profile update

---

## Design documents

Before changing behaviour, persistence, or APIs, read:
- `requirements.md` — product scope & business rules
- `LLD.md` — architecture, module boundaries, API contracts, workflows
- `er diagram.md` — data model, tables, constraints, indexes

These are the source of approved requirements. Code reflects current implementation, not necessarily approved design.

---

## Non-negotiable rules (summary)

- Derive acting user from verified auth context; never trust client-supplied `user_id`.
- Money stored as `NUMERIC(14,2)`, never floats.
- Income does not count toward expense budgets.
- Shared-expense creator is included as participant; shares must sum to total.
- Payment requests/links/reports are **not** proof of payment.
- PostgreSQL is source of truth; Redis is infrastructure only.
- Secondary notification failures must not undo committed core operations.

See `CLAUDE.md` for the full project instructions.