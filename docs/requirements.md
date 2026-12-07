# Features 
1. Authentication
2. Crud operations on transactions
3. Set budgets for different categories of expenses(income eill be a category to)
4. Budget alerts
5. Analytics monthly reporting
6. Dark mode
7. Search transaction filtering
8. Exporting to csv(probably)
9. Currency converter
10. Payment requests(split,payment tool, confirmation, transaction creation)

# Actors : user

# feature to functional requirement

# Functional Requirements: Expense Tracker & Sharing Platform

## 1. Authentication
- **FR-1.1 User Registration:** Users can create an account using an email address or phone number and password, or sign up via third-party OAuth2 providers (e.g., Google).
- **FR-1.2 User Login & Logout:** Registered users can authenticate with valid credentials and terminate active sessions securely.
- **FR-1.3 Password Recovery:** Users can request a password reset link via email and set a new password after token verification.
- **FR-1.4 Session & Access Control:** The system maintains authenticated user sessions and restricts access to private transactions, budgets, and messages to authorized users only.
-**FR-1.5 secure identity management:** The system shall store passwords using a secure, salted password-hashing algorithm and shall never store plaintext passwords.

## 2. CRUD Operations on Transactions
- **FR-2.1 Create Transaction:** Users can create an income or expense transaction with an amount, transaction type, date, currency, and optional category, payment method, notes and tags.
- **FR-2.2 Read Transactions:** Users can view a list of their transactions and inspect full details of any individual transaction.
- **FR-2.3 Update Transaction:** Users can edit fields of an existing transaction (such as amount, category, date, or notes), with totals and budgets recalculated automatically.
- **FR-2.4 Delete Transaction:** Users can delete an existing transaction (with confirmation or undo/soft-delete support), updating balances, budgets, and reports accordingly.

## 3. Category Budgets
- **FR-3.1 Create & Edit Budgets:** Users can set periodic (e.g., monthly) target limits for individual expense categories and set target goals/baselines for an category.
- **FR-3.2 Category Management:** Users can select default categories or create custom categories assigned to either `Expense` or `Income`.
- **FR-3.3 Budget Progress Tracking:** The system calculates real-time spending against each expense budget and tracks actual inflows against the income goal.

## 4. Budget Alerts
- **FR-4.1 Configurable Thresholds:** Users can define alert thresholds (e.g., 75%, 90%, and 100% of a category budget).
- **FR-4.2 Alert Triggering & Delivery:** When spending reaches or exceeds a configured threshold, the system generates an in-app notification identifying the category, amount spent, and remaining budget.
- **FR-4.3 Duplicate Alert Prevention:** The system prevents repeated spam alerts for the same threshold within the same budget period unless the budget limit or transaction changes.

## 5. Analytics & Monthly Reporting
- **FR-5.1 Monthly Summary Metrics:** The system computes monthly totals for income, expenses, net savings/cash flow, and month-over-month percentage changes.
- **FR-5.2 Category & Trend Breakdowns:** Users can view visual breakdowns (e.g., charts/graphs) of expenses by category, income vs. expense comparisons, and multi-month spending trends.
- **FR-5.3 Period Filtering:** Users can switch between months/years to inspect historical and current reporting periods.

## 6. Dark Mode(optional)
- **FR-6.1 Theme Toggle:** Users can switch the application interface between Light Mode and Dark Mode.
- **FR-6.2 System Preference & Persistence:** The app can default to the user's OS/system theme preference and persist the selected theme across sessions and devices.

## 7. Search & Transaction Filtering
- **FR-7.1 Keyword Search:** Users can search transactions by keywords in notes, descriptions, or category names.
- **FR-7.2 Multi-Criteria Filtering:** Users can filter transactions by date range, transaction type (income/expense), category, minimum/maximum amount, and shared/split status.
- **FR-7.3 Combine & Reset Filters:** Multiple filters can be applied simultaneously, and users can clear all active filters with one action.

## 8. Exporting to CSV
- **FR-8.1 CSV Generation:** Users can export their filtered or full transaction history as a `.csv` file.
- **FR-8.2 Standardized Columns & Escaping:** Exported CSV files include clear headers (e.g., Date, Type, Category, Amount, Currency, Notes) and properly escape special characters and commas.

## 9. Currency Converter
- **FR-9.1 Currency Selection & Conversion:** Users can view amounts or convert values between supported currencies using up-to-date or cached exchange rates.
- **FR-9.2 Base Currency & Display:** Users can set a preferred display/base currency and see exchange rate context (and timestamp) when converting amounts.

## 10. User Messaging, Split Sharing, Payment Links & Payment Confirmation
- **FR-10.1 Direct Messaging:** Users can send and receive notifications from other users regarding shared expenses, splits, or due amounts.
- **FR-10.2 Split & Due Amount Sharing:** user can split the due amount through equally ,doudge, percentage, custom amount entering.
- **FR-10.3 Payment Link Attachment:** Users can attach a payment link (deep link or payment gateway checkout link or UPI ID) to a message or due-amount prompt so the recipients can pay directly.
- **FR-10.4 Payment Confirmation & Settlement Sync:** The system records payment confirmation (via payment webhook/callback and/or manual payer/payee confirmation), marks the due amount as settled/partially paid, notifies both users, and updates shared balances.

# Business Rules        
1. Every transaction must belong to a user.
2. A user must only be able to view or modify their own private transactions.
3. A budget belongs to one user and one expense category.
4. Income must not be counted as an expense.
5. A shared expense must maintain information about all participants and their individual shares.
6. A payment request is not the same as a completed payment.
7. Deleting a user must not accidentally destroy financial records needed by other users.
8. transaction may/may not have expense category.
9. Transaction amounts must be positive.
10. Every shared expense must have valid participant allocations.
11. A user cannot participate in a shared expense without authorization.
12. Payment settlement must be traceable.
13. A transaction must have a currency.
14. available funds and income completely optional


# product-design related to balancing income,expenses,available funds,category budget
1. Income recording should be optional.
2. Opening available funds should be optional.
3. Category budgets represent spending limits, not actual funds.
4. Payments received increase available funds.
5. Payments made decrease available funds.
6. Ordinary expenses decrease available funds.
7. Ordinary income increases available funds.
8. Savings analytics should be calculated separately from available funds.