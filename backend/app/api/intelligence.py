"""Read-only API over the intelligence engine."""

from collections.abc import Callable

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.config import DEFAULT_DB_PATH, get_settings
from app.schemas.intelligence import IntelligenceReport
from app.services.engine import analyze_snapshot
from app.services.scenario import apply_scenario
from app.services.snapshot import Snapshot, load_snapshot

router = APIRouter(prefix="/api", tags=["intelligence"])


def load_report(adjust: Callable[[Snapshot], Snapshot] | None = None) -> IntelligenceReport:
    settings = get_settings()
    if not settings.database_url and not DEFAULT_DB_PATH.exists():
        raise HTTPException(status_code=503, detail="Database not found. Seed it first.")
    db_engine = create_engine(settings.sqlalchemy_url)
    try:
        with Session(db_engine) as session:
            snapshot = load_snapshot(session)
    finally:
        db_engine.dispose()
    return analyze_snapshot(adjust(snapshot) if adjust else snapshot)


@router.get("/report", response_model=IntelligenceReport)
def get_report() -> IntelligenceReport:
    return load_report()


@router.get("/simulate", response_model=IntelligenceReport)
def get_simulation(
    demand_increase: int = Query(0, ge=0, le=200),
    shipment_delay: int = Query(0, ge=0, le=60),
    inventory_reduction: int = Query(0, ge=0, le=90),
) -> IntelligenceReport:
    return load_report(
        lambda s: apply_scenario(s, demand_increase, shipment_delay, inventory_reduction))