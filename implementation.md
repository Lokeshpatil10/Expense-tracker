Tech Stack
Language Python
Backend	FastAPI
Frontend HTML, CSS, JavaScript
Database PostgreSQL
ORM	SQLAlchemy
Migrations Alembic
Validation Pydantic
Background tasks Celery
Message broker/cache Redis
Real-time FastAPI WebSockets
Testing	Pytest, HTTPX, Postman
Version control	Git, GitHub
Local environment Docker Compose

This is deliberately a modular monolith. You don't need microservices for this project.
Implementation sequence

The sequence I recommend is:
1. Foundation
   FastAPI setup, PostgreSQL connection, SQLAlchemy, Alembic, configuration, testing setup.
2. Authentication and users
   Registration, login, password hashing, authentication, authorization, profile.
3. Categories and transactions
   Category management, transaction CRUD, ownership validation, search, filtering, pagination.
4. Budgets and alerts
   Budget management, spending calculations, threshold detection.
5. Notifications and background processing
   Notification persistence, outbox, Celery workers, email delivery, retries.
6. Analytics and dashboard

   Monthly reports, expense breakdowns, dashboard APIs.
7. CSV export
   Filtered exports and background processing for large exports.
8. Shared expenses
   Split calculations, participants, payment submission and confirmation.
9. Messaging and WebSockets
   Persistent messages, real-time delivery, reconnect handling.
10. External integrations
    Currency API, Google OAuth, and eventually payment gateway/webhooks.
11. Polish and deployment
    Dark mode, responsive UI, security review, Docker, deployment, README.