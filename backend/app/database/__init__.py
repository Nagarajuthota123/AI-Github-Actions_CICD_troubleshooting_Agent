"""PostgreSQL database integration using SQLAlchemy and Psycopg."""

from app.database.base import Base
from app.database.models import Diagnosis, Investigation, InvestigationLog, Repository
from app.database.repository import HistoryRepository
from app.database.session import (
    DatabaseNotConfiguredError,
    DatabaseUnavailableError,
    get_db,
    get_engine,
    get_session_factory,
    init_db,
    normalize_database_url,
)

__all__ = [
    "Base",
    "DatabaseNotConfiguredError",
    "DatabaseUnavailableError",
    "Diagnosis",
    "HistoryRepository",
    "Investigation",
    "InvestigationLog",
    "Repository",
    "get_db",
    "get_engine",
    "get_session_factory",
    "init_db",
    "normalize_database_url",
]
