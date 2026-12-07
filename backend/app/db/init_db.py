"""Create or reset database tables."""

from sqlalchemy.engine import Engine

import app.models  # noqa: F401  (importing registers every table on Base.metadata)
from app.db.base import Base
from app.db.session import get_engine


def init_db(engine: Engine | None = None) -> Engine:
    """Create any missing tables. Safe to call repeatedly."""
    engine = engine or get_engine()
    Base.metadata.create_all(bind=engine)
    return engine


def reset_db(engine: Engine | None = None) -> Engine:
    """Drop every table and recreate it empty."""
    engine = engine or get_engine()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    return engine
