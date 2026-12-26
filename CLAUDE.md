# ExpenseFlow — Claude Code Project Instructions

Read this file before making changes. The project design documents are the source of approved requirements and architecture; do not assume they have already been read.

## 1. Project overview

ExpenseFlow is a multi-user personal finance and expense-sharing application.

Initial stack:
- Python, FastAPI
- PostgreSQL
- SQLAlchemy 2.x, Alembic
- Pydantic
- Celery with Redis as broker
- FastAPI WebSockets
- Pytest and HTTPX

Architecture: **modular monolith**. Do not introduce microservices or new infrastructure without explicit approval.

## 2. Required design documents

Before implementing a feature or changing APIs, business logic, data models, or architecture, inspect the relevant sections of:

1. `requirements.md` — product scope, functional requirements, business rules, non-functional requirements.
2. `LLD.md` — module boundaries, API contracts, workflows, dependencies, integrations, error handling and implementation sequence.
3. `er diagram.md` — ER diagram, tables, columns, relationships, constraints, indexes and deletion rules.

The ER diagram is currently inside `er diagram.md`. If filenames differ, locate the actual files and tell the user. If a document is missing, do not pretend it was read.

At the start of a meaningful task:
- Read the relevant sections of these documents.
- Inspect existing source code, migrations and tests.
- Briefly state the requirements and design constraints that apply.
- Propose the implementation flow before making substantial changes.

Do not read every document in full for a tiny task; read the relevant sections. But always check the design before changing behaviour or persistence.

## 3. Source of truth and conflicts

Use each document for its intended purpose:
- `requirements.md` defines **what the product must do**.
- `LLD.md` defines the **intended architecture, modules, API contracts and workflows**.
- `er diagram.md` defines the **intended data model and integrity rules**.
- Source code shows **what is currently implemented**, not automatically what is correct or approved.

If documents conflict with each other or with the code:
1. Do not silently choose an interpretation.
2. Explain the conflict and affected behaviour/data.
3. Recommend the smallest safe resolution.
4. Ask the user when the decision changes product behaviour, data meaning, security, API compatibility or architecture.
5. After approval, update the relevant documentation and implementation together.

Never invent business rules to fill gaps. Label assumptions and ask when they materially affect behaviour or stored data.

## 4. Non-negotiable business and data rules

Preserve these unless the user explicitly approves a documented change.

### Users and authorization
- Derive the acting user's identity from verified authentication context.
- Never trust a client-supplied `user_id` to establish ownership.
- Enforce authorization in backend services/queries, not only in the frontend.
- Users may access only their own private records.
- Shared-expense data and messages are accessible only to authorized participants.
- Only the shared-expense creator may confirm another participant's manually reported payment.

### Transactions, categories and budgets
- Every personal transaction belongs to one user.
- Amounts must be positive; currency must be explicit.
- Transaction category is optional.
- Transaction type is `income` or `expense`.
- Income is not expense and must not count toward expense-budget progress.
- A budget belongs to one user and one of that user's expense categories.
- Budgets are spending limits, not actual available funds.
- Archive categories rather than deleting historical references.
- Use decimal database types for money; never persist financial amounts as floating-point values.

### Shared expenses and settlements
- The creator is included as a participant.
- Participant shares must sum to the shared-expense total.
- A payment request, link click or participant report is not proof of completed payment.
- Initial manual payment states are `pending`, `awaiting_confirmation` and `paid`.
- Preserve payment submission and confirmation timestamps.
- Creating a shared expense and its participants must be atomic.
- Settlements affect tracked fund movements but must not be double-counted as ordinary income/expenses in savings analytics.
- Deactivating a user must not cascade-delete shared history needed by other participants.

### Notifications and background work
- PostgreSQL is the durable source of truth.
- Redis is infrastructure (broker/cache/pub-sub), not the source of truth for financial records.
- A secondary email/notification failure must not undo an already committed core operation.
- Prevent duplicate logical events with stable deduplication keys and idempotent handling.
- Use the transactional outbox where committed database changes must reliably trigger asynchronous work.

## 5. Architecture and code organization

Follow the dependency direction:

`Router/API -> Service -> Repository -> PostgreSQL`

Responsibilities:
- **Router/API:** HTTP boundary, request/response handling, dependency wiring and status codes. Keep business rules and complex SQL out of routers.
- **Schema:** Pydantic request/response validation and serialization.
- **Service:** business rules, authorization, orchestration and transaction boundaries.
- **Repository:** SQLAlchemy queries and persistence; do not put product policy here.
- **Model:** SQLAlchemy mapping of persisted entities.
- **Integration adapter:** isolate external-provider calls.
- **Worker/task:** perform background work by calling shared services; do not duplicate business rules.

Keep modules cohesive, avoid circular imports, and do not add abstractions without a concrete need.

## 6. Database and migrations

- Inspect `er diagram.md` before changing tables, columns, relationships, constraints or indexes.
- Use consistent SQLAlchemy 2.x typed mappings.
- Use Alembic migrations for schema changes. Do not rely on `create_all()` as the production migration strategy.
- Review generated migrations manually; consider upgrade, downgrade and data-loss implications.
- Enforce row-level invariants with 
 constraints where possible, and validate business rules in services as needed.
- Use database transactions for multi-row operations that must succeed or fail together.
- Do not drop or rewrite existing data/columns without explaining the migration and risk.
- Avoid storing values that should be derived unless there is a documented reason.

## 7. API, validation and error handling

- Follow API conventions and contracts in `LLD.md`.
- Use Pydantic at request/response boundaries.
- Treat input validation, authorization, business-rule checks and database constraints as distinct layers.
- Use `PATCH` for partial updates where specified.
- Return consistent errors and appropriate HTTP status codes.
- Avoid leaking whether another user's private resource exists when the design calls for a non-disclosing `404`.
- Do not automatically retry financial writes unless idempotency is designed.
- Never return success before the required database transaction commits.

## 8. Workflow for every meaningful task

### Before coding
1. Restate requested behaviour and acceptance criteria.
2. Read relevant requirements, LLD and schema sections.
3. Inspect existing implementation, related modules, migrations and tests.
4. Identify likely files to change and explain the proposed flow.
5. Identify security, integrity, failure and migration implications.
6. Ask before coding if a material requirement/design decision is ambiguous.

### During coding
1. Work on one feature or coherent task at a time.
2. Make the smallest complete change that fits the architecture.
3. Reuse existing patterns only after checking they are appropriate.
4. Do not refactor unrelated code or add speculative features.
5. Do not silently change API contracts, database semantics or business rules.
6. Add or update tests with the implementation.

### After coding
1. Run relevant tests and configured checks; report exactly what ran.
2. Review the diff for unrelated changes, secrets, unsafe queries and missing authorization.
3. Summarize changed files and explain the request/data flow.
4. Report tests not run and remaining risks.
5. Update `LLD.md`, `er diagram.md` or `requirements.md` when an approved design decision changes. Do not alter docs merely to justify an accidental implementation mistake.

## 9. Testing expectations

For each feature, consider:
- Happy path and invalid/boundary input.
- Unauthenticated access.
- A user attempting to access another user's resource.
- Missing or archived related records.
- Database constraint/transaction failure.
- Duplicate requests or concurrent updates where relevant.
- External-provider or worker failure where relevant.

Test observable behaviour and business invariants. Do not weaken/delete tests just to make an implementation pass.

## 10. Explain the work to the user

The user is learning backend engineering while using an AI coding agent. Do not act as an unreviewed code generator.

For meaningful changes:
- Explain the purpose of important files and layers.
- Explain unfamiliar Python, FastAPI, SQLAlchemy or Alembic constructs when they appear.
- Distinguish framework behaviour from application code.
- Explain important trade-offs without unrelated theory.
- Do not claim something works unless tested; label unverified behaviour clearly.
- If the user asks for a plan/explanation only, do not modify files.

Be concise, but do not omit security, data-integrity or migration implications.

## 11. Scope discipline

This is a learning-focused, portfolio-quality modular monolith. Prefer reliable, understandable implementation over premature complexity.

Do not add these without a concrete requirement and user approval:
- Microservices or Kubernetes
- Elasticsearch
- A separate payment ledger
- Distributed caching everywhere
- Extra queues/infrastructure
- Complex event-driven architecture beyond the documented outbox/background-job needs

Implement later-phase integrations, especially payment-gateway verification, only when the user starts that milestone and provider decisions are made.

## 12. Frontend Integration

**Frontend Framework**: The project is designed to work with a modern frontend (Vite + Vue.js/React or SvelteKit recommended).

**Frontend Location**: `frontend/` directory to be created at the project root.

**API Base URL**: `http://localhost:8000/api/v1` (backend runs on port 8000 by default)

### Frontend Requirements:
- Auth token stored in `localStorage` under key `access_token`
- Send `Authorization: Bearer <token>` header for protected endpoints
- CSRF protection via SameSite cookies for state-changing operations

### Development:
```bash
# Backend
uvicorn app.main:app --reload --port 8000

# Frontend (React + Vite)
cd frontend
npm install
npm run dev --port 5173
```

### Frontend Structure:
```
frontend/
├── index.html              # Main HTML file
├── css/
│   └── styles.css          # Styles
└── js/
    ├── api.js              # API helper functions
    ├── auth.js             # Auth state management & Google Sign-In
    └── login.js            # Login/Register form handlers
```

**Note**: Using vanilla HTML/CSS/JavaScript (no React/Vue/Svelte). Google Sign-In integration included via Google Identity Services.

### Frontend Features:
- Login/Register forms with validation
- JWT token storage in localStorage
- Protected dashboard route
- Auto-redirect after auth
- User profile display
- Logout functionality

## 13. Deployment Configuration

**Environment Variables Required**:

| Variable | Description | Development Value | Production |
|----------|-------------|-------------------|------------|
| `DATABASE_URL` | PostgreSQL connection string | `sqlite:///./test.db` | `postgresql+psycopg://...` |
| `SECRET_KEY` | JWT signing key (min 32 chars) | `expenseflow-secret-key-change-in-production-please` | Generate secure random key |
| `GOOGLE_CLIENT_ID` | Google OAuth client ID | Development app credentials | Production Google Cloud project |
| `GOOGLE_CLIENT_SECRET` | Google OAuth client secret | Development app credentials | Production Google Cloud project |
| `FRONTEND_URL` | CORS allowed origin | `http://localhost:5173` | `https://app.expenseflow.app` |

### Local Development Setup:

1. **Database**: PostgreSQL 14+ with `gen_random_uuid()` extension enabled
   ```sql
   CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
   ```

2. **Redis**: Required for Celery broker
   ```bash
   # macOS with Homebrew
   brew install redis
   brew services start redis
   ```

3. **Google OAuth**: Create credentials at https://console.cloud.google.com/apis/credentials
   - OAuth 2.0 Client ID
   - Authorized redirect URI: `http://localhost:5173/auth/google/callback`

4. **JWT Secret**: Generate using:
   ```python
   import secrets
   print(secrets.token_urlsafe(32))
   ```

**Note**: Update `app/auth/security.py` SECRET_KEY to use environment variable:
```python
import os
SECRET_KEY = os.getenv("SECRET_KEY")
```
