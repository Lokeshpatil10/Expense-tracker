from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, budgets, categories, notifications, transactions, users
from app.core import errors, logging

# Initialize logging (dev mode by default)
logging.setup_logging()
logger = logging.get_logger("main")

app = FastAPI(title="ExpenseFlow")
errors.register_exception_handlers(app)

# CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check_endpoint() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(auth.router, prefix="/api/v1")
app.include_router(budgets.router, prefix="/api/v1")
app.include_router(categories.router, prefix="/api/v1")
app.include_router(notifications.router, prefix="/api/v1")
app.include_router(transactions.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")

logger.info("ExpenseFlow application started")
