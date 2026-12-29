from collections.abc import Generator

from loguru import logger
from sqlalchemy import Engine, create_engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.security import get_credential_manager
from app.database.base import Base


class DatabaseNotConfiguredError(RuntimeError):
    """Raised when DATABASE_URL is missing or empty."""


class DatabaseUnavailableError(RuntimeError):
    """Raised when the database cannot be reached or initialized."""


def normalize_database_url(raw_url: str) -> str:
    """Normalize PostgreSQL URLs to use the psycopg v3 SQLAlchemy driver."""
    url = raw_url.strip()
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None
_active_url: str | None = None


def create_db_engine(database_url: str) -> Engine:
    """Create a SQLAlchemy engine with safe defaults for PostgreSQL or SQLite."""
    normalized = normalize_database_url(database_url)
    if normalized.startswith("sqlite"):
        return create_engine(
            normalized,
            connect_args={"check_same_thread": False},
        )
    return create_engine(
        normalized,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 5},
    )


def get_engine() -> Engine:
    """Return the lazily initialized SQLAlchemy engine for the configured DATABASE_URL."""
    global _engine, _session_factory, _active_url

    raw_url = get_credential_manager().get_database_url()
    if not raw_url:
        raise DatabaseNotConfiguredError(
            "DATABASE_URL is not configured. Set DATABASE_URL in your environment."
        )

    normalized = normalize_database_url(raw_url)
    if _engine is None or _active_url != normalized:
        _engine = create_db_engine(normalized)
        _session_factory = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=_engine,
        )
        _active_url = normalized

    return _engine


def get_session_factory() -> sessionmaker[Session]:
    """Return the configured SQLAlchemy session factory."""
    get_engine()
    if _session_factory is None:
        raise DatabaseUnavailableError("Database session factory is not initialized.")
    return _session_factory


def init_db() -> bool:
    """Create database tables if DATABASE_URL is configured and reachable."""
    # Import models so metadata registers all tables before create_all.
    from app.database import models  # noqa: F401

    try:
        engine = get_engine()
        Base.metadata.create_all(bind=engine)
        logger.info("Database schema verified successfully")
        return True
    except DatabaseNotConfiguredError:
        logger.warning(
            "DATABASE_URL is not set; investigation history persistence is disabled"
        )
        return False
    except SQLAlchemyError as exc:
        logger.warning(
            "Could not initialize database tables ({}); history persistence unavailable",
            type(exc).__name__,
        )
        return False


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a SQLAlchemy session."""
    session_factory = get_session_factory()
    db = session_factory()
    try:
        yield db
    finally:
        db.close()
