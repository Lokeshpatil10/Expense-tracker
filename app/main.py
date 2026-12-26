from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.logging import setup_logging, get_logger
from app.api import auth, users

# Initialize logging (dev mode by default)
setup_logging()
logger = get_logger("main")

app = FastAPI(title="ExpenseFlow")

# CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
def health_check():
    return {"status": "ok"}

app.include_router(auth.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")

logger.info("ExpenseFlow application started")
