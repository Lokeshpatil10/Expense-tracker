# ExpenseFlow: Agent Instructions

ExpenseFlow is a multi-user personal-finance and expense-sharing app, built as a **modular monolith**.

**Stack:** Python, FastAPI, PostgreSQL, SQLAlchemy 2.x, Alembic, Pydantic, Pytest + HTTPX, Celery + Redis, FastAPI WebSockets, HTML/CSS/JavaScript.

This is the intended stack. Check the repository and dependency files to see what is actually installed.

## 1. Before you code

1. Read the relevant parts of:
   - `requirements.md`: what the product must do
   - `LLD.md`: modules, API boundaries, workflows, error handling
   - `database_schema.md`: tables, constraints, ER diagram, deletion rules
   - `AI_DEVELOPMENT_WORKFLOW.md`: planning, implementation and review steps
2. Inspect the existing code, migrations, tests and configuration. Search for an existing implementation first.
3. Present a short plan: acceptance criteria, files to change, tests.
4. Before building an endpoint, agree its request and response fields, status codes, pagination and validation. The LLD endpoint list is not a final API contract.

Code and tests show what exists, not what is approved. If they disagree with the documents, state the conflict, propose the smallest fix, and ask.

## 2. Ask the project owner first

- Changing product behaviour, stored data, security, API contracts, module boundaries or architecture
- Adding a framework, database, queue, cache, service, platform or infrastructure component
- Changing token/session handling, password hashing, OAuth linking or reset-token lifecycle
- Deleting, resetting, squashing or rewriting migrations (also needs a database-state plan)

After an approved design change, update the design document and the code together.

## 3. Layers

`Router -> Service -> Repository -> PostgreSQL`

| Layer | Does | Does not |
|---|---|---|
| Router | Routes, schemas, status codes, dependencies, error mapping | Query the database, hold business rules, call another router |
| Service | Business rules, ownership checks, transaction boundaries, application errors | Return FastAPI responses or raise `HTTPException` (unless already an approved convention) |
| Repository | SQLAlchemy queries using the supplied session | Authenticate, decide policy, create sessions, commit part of a multi-step operation |

- SQLAlchemy models and Pydantic schemas stay separate. Neither holds workflows.
- Background tasks call services. They do not copy business rules.
- External providers go behind an integration adapter.
- PostgreSQL is the source of truth, not Redis.
- Save data before sending WebSocket, email or notification updates.

## 4. Files and code changes

- Recorded locations: `app/auth/`, `app/models/`, `app/database.py`, `app/logger.py`, `app/main.py`, `alembic/`, `tests/`, `frontend/`. Confirm them in the live repository.
- Follow the existing layout (central-layer or feature-local). Never mix the two.
- Extend existing files before creating new ones. No `*_new.py` or `*_v2.py`.
- No speculative abstractions, one-off `utils` packages, empty placeholders or new dependencies for things the stack already does.
- Change only what the task needs. No unrelated refactoring, renaming or moving.

## 5. Naming

- Files, packages, functions, variables: `snake_case`
- Classes: `PascalCase`. Models are singular (`Transaction`).
- Schemas: `TransactionCreate`, `TransactionRead`, `TransactionUpdate`
- Exceptions end in `Error`. Constants use `UPPER_SNAKE_CASE`. Booleans start with `is_`, `has_` or `can_`.
- One term per concept (`transaction`, not `txn`). Specific names (`transaction_id`, not `id`).
- Repositories describe data access (`list_transactions_for_user`), services describe use cases (`calculate_budget_progress`), route handlers end in `_endpoint`.

## 6. Imports

For project code, use absolute imports from `app` (confirm it is the root) and import **modules, not functions**:

```python
# Correct
from app.repositories import transaction_repository
from app.models import transaction as transaction_model

# Wrong
from app.repositories.transaction_repository import get_transaction_by_id
from app.repositories import transaction_repository as repo
from repositories import transaction_repository
```

- The only allowed alias is `<name>_model` for model modules.
- Standard-library and third-party symbols may be imported directly.
- No wildcard imports. No local imports except for a documented circular or optional dependency.
- Order: standard library, third-party, project. Ruff sorts them.

## 7. Database

- Use the existing engine and `get_db` session.
- Use `Decimal` and `NUMERIC` for money, never `float`. Store currency codes and timezone-aware timestamps.
- A multi-row operation is one transaction, committed once by the service. Report success only after the commit.
- Enforce invariants with database constraints where possible.
- Paginate lists, avoid N+1 queries, add indexes only when needed.
- Schema changes go through Alembic. Review upgrade and downgrade, data-loss and locking risks, and test on a disposable database. Do not use `create_all()` in production.

## 8. Validation and security

- Pydantic checks shape, type and format. Services check ownership and database-dependent rules.
- Follow the installed Pydantic version. For PATCH, treat omitted and `null` differently where the contract requires it.
- Take the user from the authentication dependency. Never trust client-supplied user IDs, owner IDs, roles or payment status.
- Scope private queries to the owner. Check participant membership for shared expenses and messages.
- Only the shared-expense creator can confirm another participant's manual payment.
- Never expose or log passwords, hashes, tokens, reset links, secrets, database URLs, authorization headers or unnecessary financial details.
- Keep secrets in environment variables. Never commit `.env`; keep `.env.example` up to date with placeholders.

## 9. Errors and logging

- Services raise application errors. Routers or a central handler map them to the documented error format.
- Status codes: `401` unauthenticated, `403` forbidden, `404` missing, `409` conflict, `422` validation, `429` rate limit, `503` temporary outage.
- Return `404` instead of `403` where the LLD requires hiding that a resource exists.
- Do not swallow exceptions. Roll back failed transactions and keep the cause (`raise NewError(...) from exc`).
- A failed email or notification must not undo a committed change. Retry it in the background.
- Do not auto-retry financial writes without idempotency.
- Use the logger in `app/logger.py`, not `print()`. Log each error once.

## 10. Testing and completion

- Test: success, invalid and boundary input, unauthenticated and cross-user access, permissions, state changes, rollback, pagination and duplicate requests, where relevant.
- Mock external services. Keep tests independent.
- Never delete or weaken a failing test to make it pass.
- Run focused tests, then the full suite, Ruff and the type checker (mypy or Pyright, only one). Use existing tool configuration and pre-commit hooks.

A task is done when the acceptance criteria are met and the checks pass. Report the files changed, decisions made, exact commands and results, and anything not verified. Never claim to have read a file or run a check that you did not.
