# ExpenseFlow — Product Requirements

**Document purpose:** Define what ExpenseFlow must do, who uses it, and the business rules the implementation must preserve.

**Status:** Requirements baseline for the first implementation. Optional and later-phase features are identified explicitly.

## 1. Product overview

ExpenseFlow is a multi-user personal finance and expense-sharing platform. A user can record income and expenses, organize spending into categories, set budgets, review analytics, and create shared expenses with other users. Participants can communicate about a shared expense and record payment confirmations.

### Goals
- Provide a reliable personal transaction history.
- Help users understand spending and budget progress.
- Support shared expenses, individual shares, and payment-status tracking.
- Keep users' private financial data isolated.
- Provide a foundation that can later support payment-provider integrations and larger workloads.

### Out of scope for the initial release
- Direct bank-account synchronization or verified bank balances.
- A full accounting ledger or double-entry bookkeeping engine.
- Microservices and multi-region deployment.
- Automated payment collection. Payment links and gateway verification are later integration work.

## 2. Actors

| Actor | Responsibilities |
|---|---|
| User | Manages their profile, transactions, categories, budgets, reports, shared expenses, messages, and notifications. |
| External identity provider | Authenticates users through OAuth (e.g. Google). |
| Email provider | Delivers password-reset and optional notification emails. |
| Currency-rate provider | Supplies exchange rates for currency conversion. |
| Payment provider (later phase) | Creates checkout/payment links and sends signed payment webhooks. |

## 3. Features

1. Authentication and account management
2. Transaction CRUD
3. Categories and budgets
4. Budget alerts and notifications
5. Monthly analytics and reporting
6. Theme preference / dark mode
7. Transaction search and filtering
8. CSV export
9. Currency conversion
10. Shared expenses, splitting, messaging, payment links, and payment confirmation

## 4. Functional requirements

### 4.1 Authentication and account management
- **FR-1.1 Registration:** A user can register using an email address or phone number and password.
- **FR-1.2 OAuth:** A user can sign in using a supported OAuth provider such as Google.
- **FR-1.3 Login/logout:** A user can create and terminate an authenticated session.
- **FR-1.4 Password recovery:** A user can request a time-limited password-reset link and set a new password after token verification.
- **FR-1.5 Identity security:** Passwords must be stored only as salted password hashes using a modern password-hashing algorithm. Plaintext passwords must never be stored.
- **FR-1.6 Access control:** Private resources must only be accessible to their owner. Shared-expense resources must be accessible only to authorized participants and permitted creators.
- **FR-1.7 Profile preferences:** A user can manage preferred currency and interface theme.

### 4.2 Transactions
- **FR-2.1 Create:** A user can record an income or expense with a positive amount, currency, transaction date, and type. Category, description, payment method, and tags are optional.
- **FR-2.2 Read:** A user can list their transactions and view an individual transaction.
- **FR-2.3 Update:** A user can partially update an owned transaction. Related totals, analytics, and budget progress must reflect the change.
- **FR-2.4 Delete:** A user can delete an owned transaction. The implementation may use soft deletion to preserve auditability.
- **FR-2.5 Ownership:** The authenticated user identity is derived from the verified session/token, never trusted from a client-supplied `user_id`.

### 4.3 Categories and budgets
- **FR-3.1 Categories:** Users can use available default categories and create custom categories.
- **FR-3.2 Category type:** Each category is classified as `expense` or `income`.
- **FR-3.3 Budgets:** A user can create and edit a time-bounded budget for an expense category (monthly initially; other periods can be added).
- **FR-3.4 Progress:** The system calculates actual spending and remaining budget from eligible expense transactions.
- **FR-3.5 Income goals:** Income goals, if implemented, are separate from expense budgets. Income is not an expense category budget.

### 4.4 Budget alerts and notifications
- **FR-4.1 Thresholds:** A user can configure thresholds such as 75%, 90%, and 100% of a budget.
- **FR-4.2 Alert generation:** When spending reaches a configured threshold, the system creates an in-app notification with the category, period, amount spent, and remaining budget.
- **FR-4.3 Duplicate prevention:** The same threshold event must not create repeated logical alerts for the same budget period.
- **FR-4.4 Delivery:** Notifications are stored and can be retrieved when the user is offline. Online users may receive real-time delivery. Email delivery is optional and asynchronous.
- **FR-4.5 Read state:** A user can mark a notification as read independently of whether delivery succeeded.

### 4.5 Analytics and reporting
- **FR-5.1 Monthly summary:** Show recorded income, expenses, and net savings/cash-flow for a selected period.
- **FR-5.2 Breakdowns:** Show expense totals by category and trends across months.
- **FR-5.3 Period selection:** Users can inspect current and historical periods.
- **FR-5.4 Correct classification:** Shared-debt settlement transfers must not be counted again as ordinary income or expense when calculating savings.

### 4.6 Theme preference
- **FR-6.1 Theme toggle:** The user can choose light or dark mode.
- **FR-6.2 Persistence:** The selected preference is saved across sessions. The interface may initially follow the operating-system preference until the user makes a choice.

### 4.7 Search and filtering
- **FR-7.1 Keyword search:** Search notes/descriptions and category names.
- **FR-7.2 Filters:** Filter by date range, type, category, amount range, and shared/personal context where supported.
- **FR-7.3 Combined filters:** Multiple filters can be applied together and cleared.

### 4.8 CSV export
- **FR-8.1 Export:** Export all or filtered transaction history to CSV.
- **FR-8.2 Format:** Include date, type, category, amount, currency, and notes/description. Escape commas, quotes, and newlines correctly.
- **FR-8.3 Authorization:** Export only records the requesting user is authorized to access.

### 4.9 Currency conversion
- **FR-9.1 Conversion:** Convert an entered amount between supported currencies using a current or cached exchange rate.
- **FR-9.2 Context:** Show the rate and the time at which it was obtained.
- **FR-9.3 Stored transaction currency:** Each transaction retains the currency in which it was recorded. Changing the user's preferred currency must not rewrite historical transaction amounts.

### 4.10 Shared expenses, messaging, and payment status
- **FR-10.1 Create shared expense:** A user can create a shared expense and add authorized participants.
- **FR-10.2 Split methods:** Support equal, percentage, and custom-amount splits.
- **FR-10.3 Allocation:** Each participant has an explicit share amount.
- **FR-10.4 Creator participation:** The creator is represented as a participant. If the creator paid the original bill, their own share is initially recorded as paid.
- **FR-10.5 Payment status:** Participants can report that they have paid. The creator can confirm the report. The system distinguishes `pending`, `awaiting_confirmation`, and `paid`.
- **FR-10.6 Messaging:** Authorized participants can send and retrieve messages associated with a shared expense.
- **FR-10.7 Payment links:** A payment link or UPI/deep link may be associated with a due/payment request. Link creation and validation rules depend on the integration selected.
- **FR-10.8 Settlement notifications:** Relevant participants are notified when payment is submitted or confirmed.
- **FR-10.9 Verification:** A clicked link is not proof of payment. Gateway-based confirmation must rely on a verified provider webhook. Manual confirmation must be explicitly identified as user-reported/creator-confirmed.

## 5. Business rules

1. Every personal transaction belongs to exactly one user.
2. Users can read or modify only their own private transactions.
3. Shared-expense access is granted only to authorized participants; creator-only actions are separately enforced.
4. A budget belongs to one user and one of that user's expense categories.
5. Income must not be included in expense totals or expense-budget progress.
6. Transaction amount must be greater than zero; transaction type determines whether it is income or expense.
7. A transaction must have a currency; category is optional.
8. A shared expense must have at least one participant and valid individual allocations.
9. The sum of participant shares must equal the shared expense total (within the currency's supported precision).
10. The creator is included as a participant.
11. A payment request or payment link is not equivalent to a completed payment.
12. Payment status changes must be traceable with submission and confirmation timestamps.
13. Deleting/deactivating a user must not cascade-delete shared financial records needed by other participants.
14. Income recording and opening available funds are optional.
15. Budgets represent spending limits, not actual money available.
16. Ordinary income increases a tracked available balance; ordinary expenses decrease it.
17. Shared settlements affect the tracked movement of funds but must not be double-counted as new income/expense in savings analytics.
18. Any displayed available balance is a user-maintained estimate based on recorded opening funds and activity, not a verified bank balance unless a bank integration is added.
19. Category deletion should be archival/deactivation by default so historical transactions retain their category association.
20. Business operations that require multiple database writes (e.g. shared expense plus participants) must be atomic.

## 6. Product rules: income, expenses, budgets, and available funds

- Income entry is optional; users can still track expenses and budgets without declaring salary.
- Opening available funds are optional.
- Category budgets are plans/limits, not funds held in an account.
- Ordinary income increases tracked available funds.
- Ordinary expenses decrease tracked available funds.
- Shared money received/sent affects tracked funds, but settlement transfers are excluded from ordinary income/expense analytics.
- Savings analytics are calculated separately from the tracked available-funds figure.
- If the user has not supplied enough information to calculate a meaningful balance (e.g. no opening balance), the UI should avoid presenting an absolute balance as authoritative.

## 7. Non-functional requirements

- **Security:** Password hashing, token/session validation, authorization at the backend, input validation, secrets stored outside source control, HTTPS/WSS in production.
- **Privacy:** Users must not be able to infer or retrieve another user's private financial records.
- **Integrity:** Database constraints and atomic transactions protect financial and shared-expense data.
- **Reliability:** A committed business operation must not be reported as failed merely because a secondary email/notification delivery failed.
- **Performance:** Paginate transaction history; index common filters; avoid N+1 queries; cache only suitable derived/reference data.
- **Maintainability:** Use a modular monolith with clear API, service, and repository boundaries.
- **Observability:** Log failures and monitor background task retries, queue depth, and external-provider failures without logging secrets.
- **Testability:** Unit-test business rules, integration-test database workflows, and test authorization boundaries.
- **Data correctness:** Use decimal database types for money, explicit currency codes, and timezone-aware timestamps for events.

## 8. Important design decisions already made

- Initial architecture: modular monolith, not microservices.
- Backend: FastAPI; relational system of record: PostgreSQL.
- ORM/migrations: SQLAlchemy and Alembic.
- Background jobs: Celery workers with Redis as broker.
- Real-time updates: WebSockets for live messages/notifications; HTTP remains the default for CRUD and history.
- Notification records and delivery state are persisted in PostgreSQL.
- Background tasks use retries with backoff and idempotent processing.
- Transactional outbox is used where a committed business change must reliably trigger asynchronous work.
- Redis is not the source of truth for financial records.
- No separate payment ledger/entity is in the initial scope. Participant payment-status tracking is the initial manual-confirmation model; verified gateway settlement is a later integration.
