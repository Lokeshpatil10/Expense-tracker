# ExpenseFlow — Low-Level Design (LLD)

**Purpose:** Explain how the requirements are translated into software modules, APIs, workflows, persistence rules, integrations, and implementation tasks. This document is intended to be readable before looking at the source code.

**Architecture style:** Modular monolith.

## 1. System context and architecture

```mermaid
flowchart LR
    U[Browser: HTML/CSS/JavaScript] -->|HTTPS JSON / WebSocket| API[FastAPI Application]
    API --> AUTH[Authentication & Authorization]
    API --> SVC[Feature Services]
    SVC --> REPO[Repositories / SQLAlchemy]
    REPO --> DB[(PostgreSQL)]
    SVC --> OUTBOX[Outbox Events]
    OUTBOX --> DISP[Outbox Dispatcher]
    DISP --> REDIS[(Redis Broker)]
    REDIS --> WORKER[Celery Workers]
    WORKER --> EMAIL[Email Provider]
    SVC --> FX[Currency Provider]
    SVC --> PAY[Payment Provider - later]
    API <-->|WebSocket| WS[Connection Manager]
    WS <--> PUB[Redis Pub/Sub when multiple app instances]
```

### Component responsibilities

| Component | Responsibility |
|---|---|
| Browser | Renders UI, sends HTTP requests, maintains WebSocket connection when real-time updates are needed. Never connects directly to PostgreSQL. |
| FastAPI API layer | Parses requests, validates request schemas, authenticates callers, invokes services, maps results/errors to HTTP responses. |
| Service layer | Implements business rules and coordinates repositories and other services. |
| Repository layer | Encapsulates SQLAlchemy queries and persistence operations. |
| PostgreSQL | Durable source of truth for users, transactions, budgets, shared expenses, messages, notifications, and outbox events. |
| Redis | Celery broker, short-lived cache, and later cross-instance WebSocket Pub/Sub. Not the durable source of truth. |
| Celery workers | Execute slow/retryable tasks such as emails, alert delivery, reports, and large exports. |
| WebSocket manager | Tracks active connections and pushes committed updates to online users. |

## 2. Module decomposition

| Module | Main responsibilities | Owns / coordinates |
|---|---|---|
| Authentication | Registration, login, logout/session lifecycle, password reset, OAuth callback, token validation | User credentials and auth identities |
| Users | Profile, preferred currency, theme | User preferences |
| Transactions | Create/read/update/delete, history, search/filter | Personal transactions |
| Categories | Default/custom categories, type, update, delete | Categories |
| Budgets | Periodic limits, progress calculation, threshold evaluation | Budgets and threshold events |
| Analytics | Monthly totals, category breakdowns, trends | Read-only aggregation across transactions |
| Shared Expenses | Create expense, calculate shares, participant access, payment-status workflow | Shared expense and participants |
| Messages | Persist and retrieve messages; enforce participant membership | Messages |
| Notifications | Create, list, mark read, delivery state, deduplication | Notification records |
| Currency | Fetch/cache exchange rates and convert values | External rate provider + Redis cache |
| CSV Export | Export authorized filtered transaction data | Export query; background worker for large files |
| Background Processing | Dispatch outbox events, send email, run reports and retries | Celery tasks/workers |
| Real-time Gateway | Authenticate WebSocket connections, authorize subscriptions, push updates | WebSocket connections and Redis Pub/Sub when scaled |

### Layering rule

`Router/API -> Service -> Repository -> PostgreSQL`

- **Router:** HTTP/WebSocket boundary. It should not contain business rules or complex SQL.
- **Service:** Business decisions, authorization rules, orchestration, and transaction boundaries.
- **Repository:** Data retrieval and persistence. It should not decide product policy.
- **Schema:** Pydantic request/response validation and serialization.
- **Model:** SQLAlchemy representation of persisted entities.

## 3. Module dependencies

```mermaid
flowchart TD
    API[API Layer] --> AUTH[Authentication]
    API --> USER[Users]
    API --> TX[Transactions]
    API --> CAT[Categories]
    API --> BUD[Budgets]
    API --> ANA[Analytics]
    API --> SH[Shared Expenses]
    API --> MSG[Messages]
    API --> NOTIF[Notifications]
    API --> CUR[Currency]
    API --> CSV[CSV Export]

    TX --> CAT
    TX --> BUD
    TX --> OUT[Outbox / Background Events]
    BUD --> NOTIF
    SH --> MSG
    SH --> NOTIF
    MSG --> RT[Real-time Gateway]
    NOTIF --> RT
    NOTIF --> OUT
    OUT --> WORK[Celery Workers]
    WORK --> EMAIL[Email Provider]
    CUR --> FX[Exchange-rate Provider]
    SH -. later .-> PAY[Payment Provider]
```

**Dependency rules**
- Feature modules depend on service interfaces, not directly on each other's routers.
- Transactions can request budget evaluation after a successful write; budget logic stays inside the Budget service.
- Shared Expenses owns participant/payment-status rules; Messages and Notifications are separate supporting modules.
- Analytics reads transaction data but does not mutate transactions.
- External provider calls are isolated behind integration/service adapters.
- Background workers call services; they do not duplicate business rules.
- Avoid circular imports by keeping shared interfaces and infrastructure in dedicated packages.

## 4. API conventions

- Prefix: `/api/v1`.
- JSON request/response bodies for normal APIs.
- Authentication: bearer access token (or secure cookie session, depending on final frontend session strategy).
- The server derives `user_id` from the verified identity. Never accept it as an authority-bearing field in a request body.
- Use pagination for collection endpoints.
- Use `PATCH` for partial updates.
- Return a consistent error envelope.
- Use `404` for an inaccessible private resource when revealing its existence would leak information.

### Error response shape

```json
{
  "error": {
    "code": "CATEGORY_NOT_OWNED",
    "message": "The selected category is not available to this account."
  }
}
```

### Initial API contract inventory

| Module | Method and path | Purpose / key input | Access |
|---|---|---|---|
| Auth | `POST /api/v1/auth/register` | Email/phone and password | Public |
| Auth | `POST /api/v1/auth/login` | Credentials | Public |
| Auth | `POST /api/v1/auth/logout` | End current session | Authenticated |
| Auth | `POST /api/v1/auth/password-reset/request` | Email | Public, rate-limited |
| Auth | `POST /api/v1/auth/password-reset/confirm` | Reset token and new password | Token-based |
| Auth | `GET /api/v1/auth/google/start` | Begin OAuth flow | Public |
| Users | `GET /api/v1/users/me` | Current profile | Authenticated |
| Users | `PATCH /api/v1/users/me` | Update preferences/profile, optional opening funds | Authenticated |
| Users | `GET /api/v1/users/me/available-funds` | Tracked available funds estimate for matching currency | Authenticated |
| Transactions | `POST /api/v1/transactions` | amount, type, currency, date, optional category/description | Authenticated |
| Transactions | `GET /api/v1/transactions` | filters + page/limit or cursor | Owner only |
| Transactions | `GET /api/v1/transactions/{id}` | Transaction detail | Owner only |
| Transactions | `PATCH /api/v1/transactions/{id}` | Partial fields | Owner only |
| Transactions | `DELETE /api/v1/transactions/{id}` | Delete/archive | Owner only |
| Categories | `GET /api/v1/categories` | List categories | Authenticated |
| Categories | `POST /api/v1/categories` | name, type | Authenticated |
| Categories | `PATCH /api/v1/categories/{id}` | Update name/type (type changes blocked while transactions use it) | Owner only |
| Categories | `DELETE /api/v1/categories/{id}` | Delete category and clear transaction links | Owner only |
| Budgets | `GET /api/v1/budgets` | month/category filters, pagination | Authenticated |
| Budgets | `POST /api/v1/budgets` | category, month, limit, currency, optional thresholds (default 75/90/100) | Authenticated |
| Budgets | `GET /api/v1/budgets/{id}` | Budget detail with calculated progress and thresholds | Owner only |
| Budgets | `PATCH /api/v1/budgets/{id}` | Update limit/currency/thresholds | Owner only |
| Budgets | `DELETE /api/v1/budgets/{id}` | Delete budget | Owner only |
| Analytics | `GET /api/v1/analytics/monthly?month=YYYY-MM` | Monthly metrics | Authenticated |
| Shared expenses | `POST /api/v1/shared-expenses` | title, total, currency, split method, participants/shares | Authenticated |
| Shared expenses | `GET /api/v1/shared-expenses` | Expenses involving current user | Participant |
| Shared expenses | `GET /api/v1/shared-expenses/{id}` | Expense and participants | Participant |
| Shared expenses | `PATCH /api/v1/shared-expenses/{id}/participants/me/payment` | Report own payment | Participant |
| Shared expenses | `PATCH /api/v1/shared-expenses/{id}/participants/{user_id}/confirm` | Creator confirms participant payment | Creator only |
| Messages | `GET /api/v1/shared-expenses/{id}/messages` | Paginated history | Participant |
| Notifications | `GET /api/v1/notifications` | Paginated list, optional `is_read` filter, unread count | Authenticated |
| Notifications | `PATCH /api/v1/notifications/{id}/read` | Mark read, idempotent | Recipient only |
| Currency | `GET /api/v1/currency/convert?from=USD&to=INR&amount=10` | Convert using cached/current rate | Authenticated |
| Export | `GET /api/v1/transactions/export?format=csv` | Export filtered transactions | Authenticated |

This is the endpoint inventory, not yet a frozen OpenAPI contract. Before coding each endpoint, finalize exact request fields, response fields, status codes, pagination shape, and validation rules.

### Example transaction request

```json
{
  "amount": "1250.00",
  "type": "expense",
  "currency": "INR",
  "category_id": "uuid-or-null",
  "transaction_date": "2026-12-19",
  "description": "Groceries",
  "payment_method": "upi"
}
```

`user_id` is deliberately absent: it comes from authenticated request context.

## 5. Important workflows

### 5.1 Create transaction

1. Browser sends `POST /transactions`.
2. Authentication verifies the access token and resolves the user.
3. Pydantic validates request shape, amount, currency, and date.
4. Transaction service checks category ownership/type and business rules.
5. Repository inserts the transaction inside a database transaction.
6. Commit succeeds; only then return success.
7. Create an outbox event for follow-up work where reliable asynchronous processing is required.
8. Budget evaluation recalculates spending for affected budget periods and detects newly crossed thresholds.
9. Notification is persisted; real-time/email delivery occurs separately.

### 5.2 Create shared expense

1. Authenticate creator.
2. Validate title, total, currency, split method, participant authorization, and shares.
3. Calculate equal/percentage/custom shares and validate sum equals total.
4. Insert shared expense and all participant rows in one PostgreSQL transaction.
5. Insert outbox event(s) in the same transaction.
6. Commit; then return the created expense.
7. Notify participants asynchronously.
8. Creator is represented in participant rows. If they paid the original bill, their share begins as `paid`.

### 5.3 Participant payment confirmation

1. Participant reports payment; server verifies participant identity.
2. Set `payment_status = awaiting_confirmation` and `payment_submitted_at`.
3. Notify creator.
4. Creator confirms; server verifies creator permission.
5. Set `payment_status = paid` and `paid_at`.
6. Notify relevant participants and push a real-time update after commit.

Manual confirmation is a user assertion, not bank verification. A gateway flow must use a verified webhook.

### 5.4 Send a message

1. Client opens WebSocket using HTTPS-upgraded WSS in production.
2. Server authenticates connection and resolves user identity.
3. User sends a message event with shared-expense ID and content.
4. Server checks that the user is a participant.
5. Save message to PostgreSQL and commit.
6. Acknowledge the sender and broadcast to authorized connected participants.
7. Offline participants retrieve the message later through HTTP history.

Persist before broadcast; WebSocket is a delivery channel, not the message store.

### 5.5 Notification lifecycle

1. A committed business event requests a notification inside the same database transaction as the business write.
2. Notification service creates one logical notification using a deduplication key.
3. If the recipient has an email and email delivery is enabled, the notification starts with `delivery_status = pending` and a minimal outbox event is inserted in the same transaction. Otherwise it starts as `skipped` and no outbox row is created.
4. The outbox dispatcher (Celery Beat) publishes pending events to the email worker and marks them published.
5. Worker claims the notification, marks `processing`, and attempts email delivery.
6. On success, mark `sent` and set `sent_at`; on retryable failure, return to `pending` and retry with backoff; on permanent failure, mark `failed`.
7. `is_read` is independent of delivery status. In-app notifications are available through HTTP regardless of email delivery.
8. Online WebSocket delivery is deferred to the real-time stage; users fetch persisted notifications over HTTP.

## 6. Background processing design

Use Celery with Redis as broker for work that should not delay the HTTP response:
- Send password-reset and invitation emails.
- Deliver notification emails.
- Evaluate or fan out non-critical alerts when appropriate.
- Generate large CSV exports.
- Generate scheduled monthly summaries.

Keep core writes synchronous: the API must not report a transaction/shared expense as successful until the database commit succeeds.

### Reliability
- Outbox events are created in the same transaction as notifications. Celery Beat runs `dispatch_outbox_events` every 5 seconds to publish pending rows; duplicate publishes are safe because workers claim notifications atomically.
- Use exponential backoff for temporary provider/network failures.
- Do not retry permanent errors indefinitely.
- Tasks must be idempotent.
- Pass stable record IDs to tasks; workers should load current data from PostgreSQL.
- Use a transactional outbox when a database commit must reliably cause an asynchronous event. Save the business record and outbox event in the same database transaction.
- The dispatcher can publish an event more than once after a crash; consumers must therefore be idempotent.
- Celery task state is operational state; notification delivery state is application data.

## 7. Real-time communication design

- HTTP remains responsible for login, CRUD, filters, transaction history, and initial message history.
- WebSockets are used for live chat, notification pushes, and shared-expense/payment-status updates.
- Authenticate at connection establishment and authorize every room/subscription and incoming event.
- Support multiple tabs/devices for one user.
- Remove disconnected sockets and reconnect with backoff.
- On reconnect, fetch missed messages/notifications using HTTP and a cursor/last-seen ID.
- Initially, one FastAPI process can manage its own sockets. When multiple app instances are deployed, use Redis Pub/Sub (or another broker) for cross-instance fan-out.
- Redis Pub/Sub is not durable; PostgreSQL remains the source of truth.

## 8. External integration design

### 8.1 Email provider
- Integrate behind an `EmailProvider` adapter.
- Use Celery for sending; never block registration/password-reset API on a slow email provider.
- Store reset tokens hashed, single-use, and time-limited.
- Keep provider credentials in environment/secret configuration.
- Retry transient errors with backoff; do not retry invalid recipient addresses forever.
- Do not log reset tokens or sensitive email contents.

### 8.2 Currency-rate provider
- Backend calls a provider adapter; browser never receives provider credentials.
- Cache rates in Redis with a defined TTL.
- Include provider/source and `fetched_at` in the conversion response.
- If provider is down, use a still-valid cached rate and clearly identify its timestamp; otherwise return a controlled service-unavailable error.
- Do not overwrite transaction currency/amount when the user's preferred display currency changes.
- Initial implementation can use one provider; provider selection is configurable.

### 8.3 Google OAuth
- Browser starts authorization redirect.
- Backend validates `state` and PKCE where applicable, exchanges authorization code server-side, validates the provider identity token, and maps provider subject to an internal user.
- Backend then issues its own application session/access token.
- Do not trust profile data supplied directly by the browser.
- Never store client secrets in frontend code.

### 8.4 Payment provider — later phase
- Backend creates a checkout/payment session using a provider adapter.
- Payment URL is returned/stored against the relevant due/payment request.
- Provider sends a webhook to the backend.
- Verify webhook signature and event authenticity before changing payment status.
- Make webhook processing idempotent using the provider event ID.
- A browser redirect or clicked payment link alone must never mark a payment as paid.
- Keep manual confirmation available as a clearly labelled fallback.
- Do not implement gateway integration until the provider, credentials, webhook contract, and test environment are selected.

## 9. Error handling policy

| Situation | Expected handling |
|---|---|
| Malformed/invalid request | `422` with field or validation code |
| Missing/invalid authentication | `401` |
| Authenticated but forbidden action | `403`, or `404` for private-resource existence protection |
| Resource not found | `404` |
| Business conflict (e.g. duplicate or invalid state transition) | `409` |
| Rate limit | `429` |
| Database temporarily unavailable | `503`; never claim the write succeeded |
| External provider unavailable | Use valid cache/fallback where safe; otherwise controlled `503` |
| Notification/email failure after core commit | Keep business operation committed; retry delivery separately |
| WebSocket disconnect | Clean up socket; client reconnects and fetches missed data |
| Duplicate background event | Idempotent consumer prevents duplicate logical effects |

## 10. Data integrity and performance decisions

- Use PostgreSQL transactions for multi-row operations.
- Use `NUMERIC`, never floating-point types, for money.
- Use timezone-aware timestamps for event times.
- Use database constraints for local invariants and service validation for cross-row business rules.
- Index common query paths: transaction owner/date, category owner/name, participant user/expense, message expense/time, notification recipient/read state.
- Paginate transaction and message history.
- Use a `LEFT JOIN`/eager loading for optional categories to avoid N+1 queries.
- Cache suitable read-heavy data (e.g. exchange rates); invalidate user dashboard cache after relevant writes.
- Avoid caching security-sensitive or rapidly changing payment state unless invalidation is rigorously designed.
- Budget thresholds may be crossed by concurrent transactions. Use a unique alert-event key per budget period and threshold to prevent duplicate logical alerts.
- Budgets are tracking/alert limits, not hard spending blocks.

## 11. Suggested backend project structure

```text
backend/
  app/
    main.py
    api/
      auth.py
      users.py
      transactions.py
      categories.py
      budgets.py
      analytics.py
      shared_expenses.py
      messages.py
      notifications.py
      currency.py
      exports.py
      websocket.py
    schemas/
    models/
    repositories/
    services/
    integrations/
      email_provider.py
      currency_provider.py
      oauth_provider.py
      payment_provider.py
    workers/
      celery_app.py
      tasks/
    core/
      config.py
      security.py
      database.py
      dependencies.py
    realtime/
      connection_manager.py
    tests/
  alembic/
  alembic.ini
  pyproject.toml
  .env.example
```

## 12. Technology stack

| Area | Choice | Reason |
|---|---|---|
| Language | Python | Already familiar; productive for backend development |
| Backend/API | FastAPI | User already knows its endpoint structure; async support and Pydantic integration |
| Database | PostgreSQL | Relational integrity, transactions, constraints, JSONB for outbox payloads |
| ORM | SQLAlchemy 2.x | Database access and model mapping |
| Migrations | Alembic | Version-controlled schema evolution |
| Validation | Pydantic | Request/response validation |
| Frontend | HTML, CSS, JavaScript | Start with fundamentals and keep frontend scope manageable |
| Background jobs | Celery | Retries, workers, scheduled tasks |
| Broker/cache | Redis | Celery broker, cache, later Pub/Sub |
| Real-time | FastAPI WebSockets | Live chat and notification updates |
| Testing | Pytest + HTTPX | Unit and API/integration tests |
| API exploration | Postman or FastAPI OpenAPI docs | Manual contract testing |
| Version control | Git + GitHub | Incremental commits and portfolio visibility |
| Local environment | Docker Compose (after Docker setup is reliable) | Reproducible PostgreSQL/Redis services |
| Deployment | Decide after local MVP | Avoid premature deployment complexity |

## 13. Implementation sequence

Implement in vertical slices: each milestone should include schema/migration, service/API, tests, and a small usable UI. Do not build all infrastructure up front.

1. **Foundation:** repository, configuration, environment variables, FastAPI app, PostgreSQL connection, SQLAlchemy, Alembic, health endpoint, test setup.
2. **Authentication and users:** registration, password hashing, login/session strategy, current-user dependency, profile/preferences, authorization tests.
3. **Categories and transactions:** category CRUD, transaction CRUD, ownership checks, validation, pagination, transaction filters.
4. **Budgets:** budget CRUD, monthly period calculations, spending progress, threshold configuration, and budget UI.
5. **Notifications and background jobs:** alert evaluation, notification persistence, outbox dispatcher, Celery worker/Beat, SMTP email adapter, retry/idempotency tests, and in-app notification center.
6. **Analytics and dashboard:** monthly summaries, category aggregation, dashboard endpoint, cache only after measuring query needs.
7. **Search and CSV export:** combined filters, CSV correctness, async export for large histories.
8. **Shared expenses:** create expense, split calculations, participant authorization, atomic persistence, creator participant, payment-status workflow.
9. **Messages and real-time:** message persistence/history over HTTP, WebSocket authentication, participant checks, reconnect behavior, Redis Pub/Sub only when multiple app instances are introduced.
10. **External integrations:** currency provider + cache, Google OAuth, then payment provider/webhooks as a separate later milestone.
11. **Polish and release:** theme preference, responsive UI, security review, integration tests, Docker Compose, deployment, README, architecture diagrams, demo data.

### Definition of done for each milestone
- Requirements/acceptance criteria are met.
- Migration is committed.
- Service and API tests pass.
- Authorization and failure cases are tested.
- API documentation is accurate.
- README/LLD decisions are updated if implementation differs from the design.

## 14. Decisions to confirm before the corresponding implementation

- Access-token/refresh-token vs secure cookie session strategy.
- Exact password-hashing library and OAuth account-linking policy.
- Whether transaction deletion is soft delete or hard delete with audit retention.
- Default category seeding and category ownership strategy.
- Budget period model: V1 uses explicit calendar months (`YYYY-MM`); custom periods and recurrence are deferred.
- Exact CSV size threshold for background export.
- Email provider and currency-rate provider.
- Payment provider and webhook contract (later phase).
- Whether the frontend is a single-page app or server-rendered pages.
