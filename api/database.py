"""SQLAlchemy SQLite database configuration and session management."""

import os
from typing import Generator, Optional

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker

DEFAULT_DB_URL = "sqlite:///./datasentinel.db"

Base = declarative_base()

engine = None
SessionLocal = None


def _create_engine(db_url: str):
    connect_args = {"check_same_thread": False} if db_url.startswith("sqlite") else {}
    return create_engine(db_url, connect_args=connect_args)


def configure_database(db_url: Optional[str] = None) -> None:
    """Configures (or reconfigures) the SQLAlchemy engine and session factory."""
    global engine, SessionLocal
    resolved_url = db_url or os.environ.get("DATASENTINEL_DB_URL", DEFAULT_DB_URL)
    if engine is not None:
        engine.dispose()
    engine = _create_engine(resolved_url)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db() -> None:
    """Creates all database tables if they do not exist."""
    if engine is None:
        configure_database()
    # Import models so they are registered with Base.metadata
    from api import models_db  # noqa: F401
    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped SQLAlchemy session."""
    if SessionLocal is None:
        init_db()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Initialize default configuration at import time
configure_database()
