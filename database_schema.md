# ExpenseFlow — Refined Database Schema

**Database:** PostgreSQL  
**Money representation:** `NUMERIC(14,2)` for ordinary two-decimal currencies; confirm precision/scale if supporting currencies with different minor-unit rules. Never use `FLOAT`/`REAL` for money.  
**Identifiers:** UUID primary keys.  
**Timestamps:** `TIMESTAMPTZ` stored in UTC.  
**Status:** Design baseline to be implemented through SQLAlchemy models and Alembic migrations.

## 1. Design principles

- PostgreSQL is the durable source of truth.
- Every private financial record has an owner.
- Foreign keys protect relationships; service authorization protects access.
- Use database transactions for operations that write multiple related rows.
- Use constraints for row-level invariants; use service validation/transaction logic for cross-row rules.
- Avoid storing values that can be reliably derived (e.g. amount spent, paid participant count).
- Deleting a category clears the category reference on historical transactions and deletes its budgets.
- Use `NUMERIC` for amounts and explicit ISO currency codes.
- The schema includes operational fields required by LLD: notification delivery state and transactional outbox.

## 2. Entity relationship overview

```mermaid
erDiagram
    USERS ||--o{ AUTH_IDENTITIES : has
    USERS ||--o{ TRANSACTIONS : owns
    USERS ||--o{ CATEGORIES : owns
    CATEGORIES ||--o{ TRANSACTIONS : classifies
    USERS ||--o{ BUDGETS : owns
    CATEGORIES ||--o{ BUDGETS : budgeted_by
    BUDGETS ||--o{ BUDGET_THRESHOLDS : configures
    BUDGETS ||--o{ BUDGET_ALERT_EVENTS : triggers
    USERS ||--o{ SHARED_EXPENSES : creates
    SHARED_EXPENSES ||--|{ EXPENSE_PARTICIPANTS : contains
    USERS ||--o{ EXPENSE_PARTICIPANTS : participates
    SHARED_EXPENSES ||--o{ MESSAGES : has
    USERS ||--o{ MESSAGES : sends
    USERS ||--o{ NOTIFICATIONS : receives
    SHARED_EXPENSES o|--o{ NOTIFICATIONS : relates_to
    USERS ||--o{ OUTBOX_EVENTS : initiates
```

`OUTBOX_EVENTS` is a technical event table and may not need a direct user FK for every event. The diagram's final relation is conceptual; its actual columns are described below.

## 3. Tables

### 3.1 `users`

| Column | Type | Null? | Rules / purpose |
|---|---|---:|---|
| `id` | UUID | No | Primary key |
| `display_name` | VARCHAR(100) | No | User display name |
| `email` | VARCHAR(254) | Yes | Unique when present |
| `phone_number` | VARCHAR(20) | Yes | Unique when present |
| `password_hash` | TEXT | Yes | Null only for OAuth-only account |
| `preferred_currency` | CHAR(3) | No | ISO currency code; default e.g. `INR` |
| `opening_available_funds` | NUMERIC(14,2) | Yes | Optional opening available funds; `NULL` means not supplied |
| `opening_funds_currency` | CHAR(3) | Yes | Currency for opening funds; required when `opening_available_funds` is set |
| `theme` | VARCHAR(10) | No | `system`, `light`, `dark` |
| `is_active` | BOOLEAN | No | Default true; deactivate rather than cascading deletion |
| `created_at` | TIMESTAMPTZ | No | Default now |
| `updated_at` | TIMESTAMPTZ | No | Updated on change |

**Constraints**
- Primary key: `id`.
- Unique indexes on normalized `email` and `phone_number` when non-null.
- At least one verified contact method or a linked auth identity must exist; enforce in service logic or a carefully designed database constraint.
- `theme` limited to supported values.
- `opening_available_funds` and `opening_funds_currency` must either both be `NULL` or both be set.
- Do not cascade-delete shared financial records when a user is deactivated.

### 3.2 `auth_identities`

Supports OAuth identities without placing provider-specific fields in the main user table.

| Column | Type | Null? | Rules / purpose |
|---|---|---:|---|
| `id` | UUID | No | Primary key |
| `user_id` | UUID | No | FK -> users.id |
| `provider` | VARCHAR(30) | No | e.g. `google` |
| `provider_subject` | VARCHAR(255) | No | Stable provider-side user identifier |
| `created_at` | TIMESTAMPTZ | No | Default now |

Unique constraint: (`provider`, `provider_subject`). A user may have multiple linked identities.

### 3.3 `transactions`

| Column | Type | Null? | Rules / purpose |
|---|---|---:|---|
| `id` | UUID | No | Primary key |
| `user_id` | UUID | No | FK -> users.id |
| `category_id` | UUID | Yes | FK -> categories.id; optional |
| `type` | VARCHAR(10) | No | `income` or `expense` |
| `amount` | NUMERIC(14,2) | No | Must be greater than zero |
| `currency` | CHAR(3) | No | Currency at time of transaction |
| `transaction_date` | DATE | No | User's financial date |
| `description` | TEXT | Yes | Optional notes |
| `payment_method` | VARCHAR(30) | Yes | Optional |
| `is_deleted` | BOOLEAN | No | Default false if soft deletion is selected |
| `created_at` | TIMESTAMPTZ | No | Default now |
| `updated_at` | TIMESTAMPTZ | No | Updated on change |

**Constraints**
- `CHECK (amount > 0)`.
- `CHECK (type IN ('income','expense'))`.
- Category, if present, must belong to the same user and have a matching type. Enforce through service validation and preferably a composite FK strategy (see section 5).
- `user_id` comes from authenticated context, never from an untrusted request field.
- The user's preferred currency is only a creation default; the transaction's stored currency is stable.

### 3.4 `categories`

| Column | Type | Null? | Rules / purpose |
|---|---|---:|---|
| `id` | UUID | No | Primary key |
| `user_id` | UUID | No | FK -> users.id |
| `name` | VARCHAR(60) | No | Category name |
| `type` | VARCHAR(10) | No | `expense` or `income` |
| `created_at` | TIMESTAMPTZ | No | Default now |
| `updated_at` | TIMESTAMPTZ | No | Updated on change |

Unique: (`user_id`, `name`) (case-insensitive uniqueness can use a functional unique index on `lower(name)`).  
A category can exist without a budget. Deleting a category sets the category reference on old transactions to `NULL` while the transactions remain.

**Default categories:** simplest initial approach is to seed standard categories for each new user. A later design can add system-owned categories if shared global defaults become necessary.

### 3.5 `budgets`

| Column | Type | Null? | Rules / purpose |
|---|---|---:|---|
| `id` | UUID | No | Primary key |
| `user_id` | UUID | No | FK -> users.id |
| `category_id` | UUID | No | FK -> categories.id; deleting category cascades budgets |
| `limit_amount` | NUMERIC(14,2) | No | Must be greater than zero |
| `currency` | CHAR(3) | No | Budget currency |
| `period_start` | DATE | No | Inclusive start |
| `period_end` | DATE | No | Inclusive end; must be >= start |
| `created_at` | TIMESTAMPTZ | No | Default now |
| `updated_at` | TIMESTAMPTZ | No | Updated on change |

**Constraints**
- Category must be an expense category owned by the same user.
- `CHECK (limit_amount > 0)`.
- `CHECK (period_end >= period_start)`.
- Prevent duplicate budgets for the same user/category/period.
- V1 represents one calendar month per budget; API accepts `month` as `YYYY-MM`.
- `amount_spent` and `remaining_amount` are calculated from transactions; do not store as authoritative columns.

### 3.6 `budget_thresholds`

Stores configurable alert percentages for each budget.

| Column | Type | Null? | Rules / purpose |
|---|---|---:|---|
| `id` | UUID | No | Primary key |
| `budget_id` | UUID | No | FK -> budgets.id, ON DELETE CASCADE |
| `threshold_percent` | NUMERIC(5,2) | No | e.g. 75.00, 90.00, 100.00, 150.00 |
| `is_enabled` | BOOLEAN | No | Default true |

Unique: (`budget_id`, `threshold_percent`). Check `0 < threshold_percent <= 999.99`; over-budget thresholds are supported. New and existing budgets default to 75, 90, and 100 unless configured otherwise.

### 3.7 `budget_alert_events`

Records that a threshold was crossed in a budget period, preventing duplicate logical alerts.

| Column | Type | Null? | Rules / purpose |
|---|---|---:|---|
| `id` | UUID | No | Primary key |
| `budget_id` | UUID | No | FK -> budgets.id, ON DELETE CASCADE |
| `threshold_percent` | NUMERIC(5,2) | No | Threshold crossed |
| `crossed_at` | TIMESTAMPTZ | No | Time detected |
| `notification_id` | UUID | Yes | FK -> notifications.id, ON DELETE SET NULL |

Unique: (`budget_id`, `threshold_percent`). Because each budget row represents one specific period, this key prevents duplicate alert events for that period. If budgets are later reused across periods, include a period identifier in the uniqueness key.

### 3.8 `shared_expenses`

| Column | Type | Null? | Rules / purpose |
|---|---|---:|---|
| `id` | UUID | No | Primary key |
| `created_by` | UUID | No | FK -> users.id |
| `title` | VARCHAR(120) | No | Expense title |
| `total_amount` | NUMERIC(14,2) | No | Must be greater than zero |
| `currency` | CHAR(3) | No | Currency for the shared expense |
| `split_method` | VARCHAR(12) | No | `equal`, `percentage`, `custom` |
| `description` | TEXT | Yes | Optional |
| `expense_date` | DATE | No | Date expense occurred |
| `created_at` | TIMESTAMPTZ | No | Default now |
| `updated_at` | TIMESTAMPTZ | No | Updated on change |

**Constraints**
- `total_amount > 0`.
- `split_method` limited to supported values.
- Creator must be represented in `expense_participants`.
- Expense and participant rows are inserted in one database transaction.

### 3.9 `expense_participants`

| Column | Type | Null? | Rules / purpose |
|---|---|---:|---|
| `id` | UUID | No | Primary key |
| `expense_id` | UUID | No | FK -> shared_expenses.id |
| `user_id` | UUID | No | FK -> users.id |
| `share_amount` | NUMERIC(14,2) | No | Must be greater than zero |
| `payment_status` | VARCHAR(24) | No | `pending`, `awaiting_confirmation`, `paid` |
| `payment_submitted_at` | TIMESTAMPTZ | Yes | Participant reported payment |
| `paid_at` | TIMESTAMPTZ | Yes | Creator confirmed payment |
| `created_at` | TIMESTAMPTZ | No | Default now |
| `updated_at` | TIMESTAMPTZ | No | Updated on change |

**Constraints**
- Unique (`expense_id`, `user_id`): a user appears once per shared expense.
- `share_amount > 0`.
- `payment_status` limited to supported states.
- `paid_at` is set only when status is `paid`; `payment_submitted_at` is set when status is `awaiting_confirmation` or later.
- Creator is a participant. If creator paid the original bill, their participant row is initially `paid`.
- The sum of all participant shares must equal `shared_expenses.total_amount`. This is a cross-row invariant: validate in the service before commit and consider a deferred constraint trigger if database-level enforcement is needed.
- Progress such as `2/6 paid` is derived from participant rows, not stored as counters.

**Payment state meaning**
- `pending`: no payment report has been submitted.
- `awaiting_confirmation`: participant reports payment; creator confirmation is pending.
- `paid`: creator has confirmed (or a verified provider event confirms in a later integration).

### 3.10 `messages`

| Column | Type | Null? | Rules / purpose |
|---|---|---:|---|
| `id` | UUID | No | Primary key |
| `expense_id` | UUID | No | FK -> shared_expenses.id |
| `sender_id` | UUID | No | FK -> users.id |
| `message_text` | TEXT | No | Non-empty after trimming |
| `created_at` | TIMESTAMPTZ | No | Default now |

Only participants may retrieve or send messages for an expense. Message history is stored in PostgreSQL; WebSocket is only the transport.

### 3.11 `notifications`

| Column | Type | Null? | Rules / purpose |
|---|---|---:|---|
| `id` | UUID | No | Primary key |
| `user_id` | UUID | No | FK -> users.id (recipient) |
| `type` | VARCHAR(40) | No | e.g. `budget_threshold`, `payment_submitted`, `payment_confirmed` |
| `title` | VARCHAR(150) | No | Display title |
| `message` | TEXT | No | Display content |
| `related_expense_id` | UUID | Yes | Optional shared-expense link; FK added with shared expenses |
| `dedupe_key` | VARCHAR(180) | Yes | Unique logical event key; unique when non-null |
| `delivery_status` | VARCHAR(16) | No | `pending`, `processing`, `sent`, `failed`, `skipped` |
| `processing_started_at` | TIMESTAMPTZ | Yes | Worker claim/lease timestamp |
| `attempt_count` | INTEGER | No | Default 0 |
| `sent_at` | TIMESTAMPTZ | Yes | Successful delivery time |
| `is_read` | BOOLEAN | No | Default false; independent of delivery |
| `created_at` | TIMESTAMPTZ | No | Default now |

**Important distinction**
- `delivery_status` describes email delivery processing.
- `skipped` means there was no recipient email or email delivery was disabled; the in-app notification still exists.
- `is_read` describes whether the user has read the notification.
- A notification can be `sent` and still unread.
- A notification can be stored and available in-app even if email delivery fails.
- Use a unique `dedupe_key` for logical events where duplicate creation must be prevented.

### 3.12 `outbox_events`

Reliable bridge between committed database changes and asynchronous work.

| Column | Type | Null? | Rules / purpose |
|---|---|---:|---|
| `id` | UUID | No | Primary key |
| `aggregate_type` | VARCHAR(50) | No | e.g. `notification` |
| `aggregate_id` | UUID | No | ID of business record |
| `event_type` | VARCHAR(80) | No | e.g. `notification.email.requested` |
| `payload` | JSONB | No | Minimal event metadata/IDs |
| `status` | VARCHAR(16) | No | `pending`, `published`, `failed` |
| `attempt_count` | INTEGER | No | Default 0 |
| `created_at` | TIMESTAMPTZ | No | Default now |
| `published_at` | TIMESTAMPTZ | Yes | Time sent to broker |
| `last_error` | TEXT | Yes | Sanitized operational error |

The business row and its outbox event are inserted in the same PostgreSQL transaction. A dispatcher publishes pending events to Redis/Celery and marks them published. A crash can cause duplicate publishing; consumers must be idempotent.

## 4. Relationship summary

| Relationship | Cardinality |
|---|---|
| User -> Transactions | One-to-many |
| User -> Categories | One-to-many |
| Category -> Transactions | One-to-many; transaction category optional |
| User -> Budgets | One-to-many |
| Category -> Budgets | One-to-many over periods |
| Budget -> Thresholds | One-to-many |
| Budget -> Alert events | One-to-many |
| User -> Shared expenses created | One-to-many |
| Shared expense -> Participants | One-to-many |
| User -> Expense participation | One-to-many |
| Shared expense -> Messages | One-to-many |
| User -> Messages sent | One-to-many |
| User -> Notifications received | One-to-many |

## 5. Important integrity rules and how to enforce them

| Rule | Enforcement |
|---|---|
| Transaction amount positive | DB `CHECK` + Pydantic validation |
| Transaction type valid | DB `CHECK` + Pydantic enum |
| Category belongs to transaction owner | Service validation plus composite FK if implemented |
| Category type matches transaction type | Service validation; optional DB trigger/composite-key design |
| Budget category belongs to same user and is expense type | Service validation plus composite FK/trigger if required |
| Shared expense shares sum to total | Service validation inside atomic DB transaction; optional deferred trigger |
| One participant row per user per expense | Unique constraint |
| Only participant can access shared expense/message | Service authorization query |
| Only creator confirms another participant's payment | Service authorization and state-transition validation |
| Duplicate threshold alert prevented | Unique constraint on budget/threshold event |
| Duplicate notification event prevented | Unique `dedupe_key` |
| User deletion does not destroy shared history | Deactivate/anonymize; avoid cascade deletion from user to shared records |

A composite-FK approach can use unique keys such as `categories(id, user_id, type)` and reference the matching columns from transactions/budgets. If this is too complex for the first migration, enforce ownership/type in services and add stronger database constraints after the schema is stable.

## 6. Recommended indexes

Create indexes based on actual query patterns and verify with `EXPLAIN ANALYZE`; do not index every column.

| Table | Index | Helps |
|---|---|---|
| users | unique normalized email; unique phone | Login/identity lookup |
| transactions | `(user_id, transaction_date DESC, id)` | User transaction history and cursor pagination |
| transactions | `(user_id, category_id, transaction_date DESC)` | Category-filtered history |
| categories | unique `(user_id, lower(name))` | User category lookup and duplicate prevention |
| budgets | `(user_id, period_start, period_end)` | User budget listing |
| expense_participants | unique `(expense_id, user_id)` | Membership check and duplicate prevention |
| expense_participants | `(user_id, expense_id)` | User's shared-expense list |
| messages | `(expense_id, created_at DESC, id)` | Message history pagination |
| notifications | `(user_id, is_read, created_at DESC)` | Notification inbox |
| outbox_events | `(status, created_at)` | Pending event dispatcher |

## 7. Deletion and retention policy

- User account deletion should first deactivate the account and follow a deliberate anonymization/retention policy.
- Do not cascade-delete shared expenses, participant rows, or messages needed by other participants.
- Category deletion is a hard delete; the foreign key `ON DELETE SET NULL` clears `category_id` on historical transactions, and budgets for that category are deleted.
- Transaction deletion policy must be finalized before implementation: soft delete is safer for auditability and recalculation.
- Notification and outbox retention/cleanup can be implemented as scheduled maintenance after core behavior is stable.

## 8. Deliberately not included in V1

- A dedicated payments/ledger table. Current design tracks manual payment submission/creator confirmation on participant rows.
- Full bank balance reconciliation or bank integrations.
- Recurring transaction schedules.
- Separate income-goal table.
- Currency-rate history table (rates are initially cached; persist historical rates only if product requirements need reproducible historical conversion).
- Global shared category catalogue.
- Message attachments and read receipts.

These can be added when a concrete requirement justifies them. Do not add tables simply because a larger production system might eventually need them.
