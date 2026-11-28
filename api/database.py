"""SQLAlchemy database configuration and session management (PostgreSQL & SQLite)."""

import os
from typing import Generator, Optional

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session, declarative_base, sessionmaker

DEFAULT_DB_URL = "sqlite:///./datasentinel.db"

Base = declarative_base()

engine = None
SessionLocal = None


def normalize_database_url(db_url: str) -> str:
    """Normalizes PostgreSQL URLs to SQLAlchemy's 'postgresql+psycopg://' dialect."""
    cleaned = db_url.strip()
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned[len("postgres://"):]
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql://"):]
    if cleaned.startswith("postgresql+psycopg2://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql+psycopg2://"):]
    return cleaned


def resolve_database_url(db_url: Optional[str] = None) -> str:
    """Resolves database URL from explicit argument, DATABASE_URL, DATASENTINEL_DB_URL, or SQLite fallback."""
    raw_url = (
        db_url
        or os.getenv("DATABASE_URL")
        or os.getenv("DATASENTINEL_DB_URL")
        or DEFAULT_DB_URL
    )
    return normalize_database_url(raw_url)


def _create_engine(db_url: str):
    if db_url.startswith("sqlite"):
        return create_engine(db_url, connect_args={"check_same_thread": False})
    return create_engine(
        db_url,
        pool_pre_ping=True,
        pool_recycle=300,
    )


def configure_database(db_url: Optional[str] = None) -> None:
    """Configures (or reconfigures) the SQLAlchemy engine and session factory."""
    global engine, SessionLocal
    resolved_url = resolve_database_url(db_url)
    if engine is not None:
        engine.dispose()
    engine = _create_engine(resolved_url)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db() -> None:
    """Creates all database tables if they do not exist and applies safe column migrations."""
    if engine is None:
        configure_database()
    # Import models so they are registered with Base.metadata
    from api import models_db  # noqa: F401
    Base.metadata.create_all(bind=engine)

    # Safely add users.is_verified on pre-existing SQLite/PostgreSQL databases
    inspector = inspect(engine)
    if inspector.has_table("users"):
        existing_cols = {col["name"] for col in inspector.get_columns("users")}
        if "is_verified" not in existing_cols:
            is_sqlite = engine.dialect.name == "sqlite"
            ddl = (
                "ALTER TABLE users ADD COLUMN is_verified BOOLEAN NOT NULL DEFAULT 1"
                if is_sqlite
                else "ALTER TABLE users ADD COLUMN IF NOT EXISTS is_verified BOOLEAN NOT NULL DEFAULT TRUE"
            )
            with engine.begin() as conn:
                conn.execute(text(ddl))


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
