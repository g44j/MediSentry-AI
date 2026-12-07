from fastapi import FastAPI

from app.api.intelligence import router as intelligence_router

app = FastAPI(title="MediSentry AI", version="0.1.0")
app.include_router(intelligence_router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "MediSentry AI"}