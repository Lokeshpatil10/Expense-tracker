# ExpenseFlow — AI-Assisted Development Workflow

This document defines how the project owner and coding agent collaborate. The agent implements; the project owner remains responsible for scope, design approval and review.

## 1. Assign work at feature level, implement at task level

Do not ask the agent to implement a broad feature in one shot, and do not micromanage every individual line/function.

Use this hierarchy:

- **Feature:** user-visible capability, e.g. Transaction CRUD.
- **Vertical slice:** one end-to-end behaviour, e.g. create a transaction.
- **Implementation task:** bounded work inside that slice, e.g. add request schema, service/repository flow, endpoint and tests.

Assign the feature as the overall goal, but require the agent to plan it and implement one vertical slice at a time. Functions are implementation details, not usually the right unit of planning: one use case often crosses router, service, repository, schema, model and tests.

## 2. Standard workflow

### Step 1 — Inspect (read-only)

Ask the agent to:
- Read relevant sections of `requirements.md`, `LLD.md`, `database_schema.md` and `AGENTS.md`.
- Inspect the existing feature and nearest comparable implementation.
- Inspect related models, migrations, dependencies, settings and tests.
- Check Git status/diff so it does not overwrite unrelated work.
- Report current behaviour and conventions found.

No files are modified during this step.

### Step 2 — Define scope and acceptance criteria

Write down:
- What the user can do after the change.
- Inputs and outputs.
- Permission/ownership rules.
- Expected error cases.
- Whether API/database contracts change.
- Explicit exclusions.

If the LLD leaves a material decision open, the agent shows alternatives and asks before coding. Examples: soft vs hard deletion, PATCH null semantics, pagination contract, budget period model or session strategy.

### Step 3 — Plan affected files and dependencies

The agent provides:
- Short request/data flow.
- Exact existing files to modify.
- New files only if necessary, with reasons.
- Dependencies on existing modules.
- Migration implications.
- Tests to add/update.
- Risks and assumptions.

Do not approve plans containing unrelated cleanup or speculative infrastructure.

### Step 4 — Approve and implement one vertical slice

After approval:
- Implement the smallest complete end-to-end behaviour.
- Keep router, service, repository, schema and model responsibilities separate.
- Do not implement adjacent features in the same task.
- Do not refactor unrelated code.
- Stop and ask if implementation reveals a material design conflict.

For a large feature, repeat the plan/approval/implementation cycle for each slice.

### Step 5 — Verify

Ask the agent to run:
- Focused tests for changed behaviour.
- Relevant broader tests.
- Ruff lint and format checks.
- The configured type checker.
- Migration checks if persistence changed.

The agent reports exact commands, results and checks not run.

### Step 6 — Review the diff

Check:
- Did it modify only planned files?
- Does request flow match the LLD?
- Are business rules in services, SQL in repositories, HTTP concerns in routers?
- Are imports/naming consistent with neighbouring code?
- Is there duplicated logic or an unnecessary abstraction?
- Is ownership checked using the authenticated user?
- Are writes atomic where required?
- Are failure paths and tests covered?

### Step 7 — Explain and commit

The agent explains:
- What changed and why.
- How the request flows through the code.
- Important Python/FastAPI/SQLAlchemy constructs used.
- Tests/checks run.
- Assumptions, known gaps and follow-up work.

Review the explanation and diff, then commit the task yourself (or explicitly delegate committing if that is your chosen workflow). Keep commits small and feature-focused.

## 3. Example: Transaction CRUD

Do not assign: "Implement transaction CRUD completely."

First assign a planning-only task for the feature. Then split it into these slices.

### Slice 0 — Inspect and finalize contract (no code)

- Read transaction requirements and schema.
- Inspect current authentication, DB session, model conventions, API patterns and tests.
- Confirm exact request/response schema and delete behaviour.
- The schema includes `is_deleted`, but the deletion policy is not finalized. Ask whether V1 uses soft delete before implementing DELETE.
- Confirm whether the Transaction model/table/migration already exists.

### Slice 1 — Create transaction

Scope:
- `POST /api/v1/transactions`.
- Request and response schemas.
- Service validation, including category ownership/type.
- Repository insert/query.
- Atomic commit using the established session pattern.
- Tests for valid create, invalid amount/type/currency, category owned by another user, unauthenticated request and DB failure/rollback where practical.

Explicitly exclude list/detail/update/delete, budget alerts, analytics, notifications and frontend work.

### Slice 2 — List transactions

Scope:
- `GET /api/v1/transactions`.
- Owner-scoped query.
- Agreed pagination and filters.
- Tests for pagination, filters, empty results and cross-user isolation.

Do not add dashboard analytics or export.

### Slice 3 — Retrieve one transaction

Scope:
- `GET /api/v1/transactions/{transaction_id}`.
- Owner-scoped lookup.
- Consistent not-found/non-disclosing behaviour.
- Tests for owner, missing record and another user's record.

### Slice 4 — Partial update

Scope:
- `PATCH /api/v1/transactions/{transaction_id}`.
- Explicit PATCH semantics for omitted vs null fields.
- Revalidate category ownership/type when category or transaction type changes.
- Ensure updated values affect later budget/analytics calculations.
- Tests for partial updates, invalid combinations and unauthorized access.

### Slice 5 — Delete/archive

Scope:
- `DELETE /api/v1/transactions/{transaction_id}`.
- Implement only after soft-delete vs hard-delete policy is confirmed.
- Tests for owner, repeated deletion and hidden/deleted records.
- Do not add audit/history tables unless approved.

After these slices pass, ask for a feature-level review against the LLD.

## 4. Example: Budget management

Break budget management into these slices:

1. **Contract/schema review:** confirm period rules, uniqueness, currency handling and whether budgets are monthly-only in V1.
2. **Create budget:** validate authenticated owner, expense category ownership/type, positive limit and duplicate-period rules from the approved design.
3. **Read/list progress:** calculate eligible expense totals from transactions; do not store `amount_spent` or `remaining_amount` as authoritative fields.
4. **Update budget:** update only approved fields; preserve period and uniqueness rules.
5. **Threshold configuration:** add/update thresholds and validate the approved percentage range.
6. **Threshold crossing:** evaluate after transaction writes; prevent duplicate logical alert events with the documented unique key.
7. **Notification delivery:** only when the notification milestone is active; keep core transaction commit independent of secondary email delivery.

Do not let a "budget CRUD" task silently introduce Celery, Redis, WebSockets, dashboard caching and scheduled reports together.

## 5. Prompt template — plan first

Copy and adapt:

> Read `AGENTS.md` and the relevant sections of `requirements.md`, `LLD.md`, and `database_schema.md`.
>
> Task: [one feature or vertical slice].
>
> This is planning-only. Do not modify files.
>
> Inspect the existing implementation, tests, migrations and configuration. Report:
> 1. Current behaviour and conventions found.
> 2. Acceptance criteria and explicit exclusions.
> 3. Exact files likely to change/create and why.
> 4. Request/data flow through router, service, repository and database.
> 5. API/schema/database implications.
> 6. Authorization, error and transaction risks.
> 7. Tests and commands needed.
> 8. Any conflict or ambiguity with design documents.
>
> Do not invent requirements or refactor unrelated code. If a material decision is unresolved, ask before proposing an implementation. Wait for approval.

## 6. Prompt template — implement an approved plan

> Implement only the approved plan for [task]. Follow `AGENTS.md` and existing project conventions.
>
> Constraints:
> - Do not add adjacent features or unrelated refactors.
> - Do not change API contracts, business rules, schema semantics or architecture without asking.
> - Reuse existing modules and dependencies; justify every new abstraction or file.
> - Keep the diff limited to approved files.
> - Add/update tests for happy paths, validation, authorization and relevant failure cases.
> - If you discover a material ambiguity or a required change outside scope, stop and ask rather than guessing.
>
> After implementation, run relevant tests and quality checks. Report exact commands/results, files changed, important decisions, LLD deviations and remaining risks. Do not claim unrun checks passed.

## 7. Prompt template — independent review

> Review the current uncommitted diff against `AGENTS.md`, the approved plan and relevant requirements/LLD/schema sections. Do not modify files.
>
> Check for:
> - Unplanned or unrelated changes.
> - API/LLD/schema deviations.
> - Inconsistent imports, aliases, naming or SQLAlchemy patterns.
> - Router/service/repository responsibility violations.
> - Missing owner/participant authorization.
> - Unsafe transaction boundaries, money types or migration changes.
> - Duplicate logic, unnecessary abstractions or dead code.
> - Missing tests or weak assertions.
> - Secrets, sensitive logging, debug prints or swallowed exceptions.
>
> Return findings by severity with file/line references. If there are no findings, say what was inspected and what remains unverified.

## 8. How to review code while learning

You do not need to understand every generated line immediately. Review in this order:

1. **Behaviour:** Can you explain what the endpoint should do?
2. **Flow:** Can you trace router → service → repository → database?
3. **Ownership:** Where does the user ID come from, and where is ownership enforced?
4. **Data:** Which model/table is read or changed? Is the migration consistent with the schema?
5. **Failure:** What happens if validation, authorization or the database fails?
6. **Tests:** Which test proves each important rule?
7. **Diff:** Are there unexplained files, abstractions, imports or unrelated edits?

Ask the agent to explain one unfamiliar file or construct at a time. Do not accept "it follows best practices" as an explanation; ask what responsibility the code has and which requirement it implements.

## 9. Prevent silent LLD deviations

For every task, ask for a requirement-to-code-to-test mapping:

| Requirement / LLD rule | Planned implementation | Test proving it |
|---|---|---|
| User can access only own transactions | Owner-scoped service/repository lookup | Cross-user access test |
| Category is optional | Nullable category field/schema | Create without category |
| Category must belong to same user and match type | Service validation | Foreign/incorrect-type category test |
| Amount must be positive | Pydantic + DB constraint | Validation and constraint tests |
| Income excluded from expense budget | Budget calculation filters expense type | Income does not change budget progress |

Any deviation must be labelled:
- implementation detail with no contract impact;
- discovered defect in the design;
- proposed design change requiring approval.

Never let the agent silently edit the LLD to match code it has already written.

## 10. Minimum practical quality tooling

Start with four tools:

- **Ruff:** linting, import sorting and formatting. Configure in `pyproject.toml`; run `ruff check` and `ruff format --check`.
- **Pytest:** unit and integration tests. Reuse existing fixtures and test database setup.
- **One type checker:** mypy or Pyright, not both initially. Choose after inspecting current typing/dependencies; begin with practical checks rather than strict mode across legacy code.
- **pre-commit:** fast deterministic checks before commits (Ruff lint/format and optionally the type checker). Keep the full test suite in the normal test/CI command if too slow for every commit.

Do not add Black or isort separately if Ruff owns formatting/import sorting. Do not add coverage, mutation testing, tox, nox or a CI platform until the basic workflow works and there is a concrete need.

Suggested commands once configured (adjust to actual project root/source layout):

```bash
ruff check .
ruff format --check .
pytest
mypy app
pre-commit run --all-files
```

Do not copy these blindly if the project uses another source root or chooses Pyright. Inspect `pyproject.toml`, requirements/lock files and current test invocation first.

## 11. Task sizing rule

A task is appropriately sized when:
- It has one clear user-visible outcome or bounded technical prerequisite.
- Acceptance criteria fit in a short checklist.
- The agent can name affected files before coding.
- It can be tested independently.
- It does not require silently deciding unrelated product behaviour.

If it touches many unrelated modules, contains multiple independently testable behaviours, or has unresolved product decisions, plan and split it before implementation.
