"""Database availability probe and persistence-store selection.

Default-with-fallback: on startup we probe the configured database with a short
connect timeout. If reachable, events persist to the ``events`` table via
``DatabaseEventStore`` and survive restarts. If the database is unavailable — its
driver is missing, or the connection times out, which is the offline-first
default for tests and the demo — we transparently fall back to
``InMemoryEventStore`` so the service still runs with NO database.

The ``DatabaseManager`` (and thus the DB driver import) is created lazily inside
``check_db`` so merely importing this module never requires a Postgres driver.
"""

from __future__ import annotations

from typing import Optional

from loguru import logger
from sqlalchemy import text

from .config import AppConfig
from .persistence import DatabaseEventStore, InMemoryEventStore

config = AppConfig()

# Probe with a short connect timeout so an unreachable DB degrades fast instead
# of hanging tests/demos for the full TCP timeout (~"2s connect probe").
_CONNECT_TIMEOUT_SECONDS = 2

db_manager = None  # lazily constructed in check_db()
db_available: bool = False


def _connect_args(db_url: str) -> dict:
    """Driver-appropriate connect args carrying the probe timeout."""
    if db_url.startswith(("postgresql", "postgres")):
        # psycopg / libpq honour connect_timeout (seconds).
        return {"connect_timeout": _CONNECT_TIMEOUT_SECONDS}
    return {}


def _get_manager():
    """Lazily build the shared DatabaseManager (imports the DB driver)."""
    global db_manager
    if db_manager is None:
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker

        url = config.DATABASE_URL
        engine_kwargs: dict = {"pool_pre_ping": True}
        connect_args = _connect_args(url)
        if connect_args:
            engine_kwargs["connect_args"] = connect_args
        if "sqlite" not in url:
            engine_kwargs.update(
                pool_size=config.DB_POOL_SIZE,
                max_overflow=config.DB_MAX_OVERFLOW,
                pool_timeout=config.DB_POOL_TIMEOUT,
            )

        class _Manager:
            def __init__(self) -> None:
                self.engine = create_engine(url, **engine_kwargs)
                self.SessionLocal = sessionmaker(
                    autocommit=False, autoflush=False, bind=self.engine
                )

            def get_session(self):
                session = self.SessionLocal()
                try:
                    yield session
                finally:
                    session.close()

            def create_tables(self) -> None:
                from shared_core.database import Base

                from . import models  # noqa: F401 - register Event metadata

                Base.metadata.create_all(bind=self.engine)

        db_manager = _Manager()
    return db_manager


def check_db() -> bool:
    """Probe database connectivity and cache the result in ``db_available``.

    Returns ``False`` (and logs a warning) if the driver is missing or the
    database is unreachable, so callers fall back to the in-memory store.
    """
    global db_available
    try:
        manager = _get_manager()
        with manager.SessionLocal() as session:
            session.execute(text("SELECT 1"))
        manager.create_tables()
        db_available = True
        logger.info("Database connected — events will persist to the events table.")
    except Exception as exc:
        db_available = False
        logger.warning(
            "Database unavailable — falling back to in-memory event store: {}", exc
        )
    return db_available


def build_store(in_memory_fallback: Optional[InMemoryEventStore] = None):
    """Return the active event store based on the last probe result."""
    if db_available and db_manager is not None:
        return DatabaseEventStore(db_manager.get_session)
    return in_memory_fallback or InMemoryEventStore()
