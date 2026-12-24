from fastapi import FastAPI

app = FastAPI(title="ExpenseFlow")

@app.get("/health")
def health_check():
    return {"status": "ok"}
