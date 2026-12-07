"""Runs the whole intelligence pipeline and returns one structured report."""

from collections import Counter
from datetime import date

from sqlalchemy.orm import Session

from app.schemas.intelligence import IntelligenceReport
from app.services.config import DEFAULT_CONFIG, EngineConfig
from app.services.expiry import build_expiry_report
from app.services.procurement import plan_procurement
from app.services.redistribution import plan_redistribution
from app.services.snapshot import Snapshot, load_snapshot
from app.services.stockout import assess_all


def analyze_snapshot(snapshot: Snapshot, config: EngineConfig = DEFAULT_CONFIG) -> IntelligenceReport:
    assessments = assess_all(snapshot, config)
    expiry = build_expiry_report(snapshot, config)
    outcomes = plan_redistribution(snapshot, assessments, config)
    procurement = plan_procurement(snapshot, assessments, outcomes, config)
    risk = Counter(a.risk_level.value for a in assessments.values())
    summary = {
        "pairs_analysed": len(assessments),
        **{f"risk_{level}": risk.get(level, 0) for level in ("critical", "high", "medium", "low", "unknown")},
        "batches_analysed": len(expiry.batches),
        "shortages": len(outcomes),
        "transfers_recommended": sum(len(o.transfers) for o in outcomes),
        "shortages_not_feasible": sum(o.status == "not_feasible" for o in outcomes),
        "procurement_recommendations": len(procurement),
    }
    return IntelligenceReport(as_of=snapshot.as_of, stockout=list(assessments.values()), expiry=expiry,
                              redistribution=outcomes, procurement=procurement, summary=summary)


def analyze(session: Session, as_of: date | None = None, config: EngineConfig = DEFAULT_CONFIG) -> IntelligenceReport:
    """Read-only analysis of the database. Never modifies inventory or creates orders."""
    return analyze_snapshot(load_snapshot(session, as_of), config)
