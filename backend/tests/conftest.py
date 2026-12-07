from datetime import date

import pytest

from app.db.init_db import init_db
from app.db.session import build_engine, get_session_factory
from app.seed.generator import generate_dataset

AS_OF = date(2026, 6, 1)
SEED = 42


@pytest.fixture
def as_of() -> date:
    return AS_OF


@pytest.fixture
def empty_session():
    """A brand-new empty in-memory database for each test."""
    engine = build_engine("sqlite://")
    init_db(engine)
    with get_session_factory(engine)() as session:
        yield session
    engine.dispose()


@pytest.fixture(scope="session")
def seeded_session():
    """One seeded in-memory database shared by read-only tests."""
    engine = build_engine("sqlite://")
    init_db(engine)
    with get_session_factory(engine)() as session:
        generate_dataset(session, seed=SEED, as_of=AS_OF)
        yield session
    engine.dispose()
