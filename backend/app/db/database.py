"""Database configuration and session management using SQLAlchemy 2.0"""

import os
import fcntl
from pathlib import Path
from typing import AsyncGenerator
from contextlib import asynccontextmanager, nullcontext

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
    AsyncEngine,
)
from sqlalchemy.orm import declarative_base
from sqlalchemy.pool import NullPool

from backend.app.core.config import get_settings

# Base class for declarative models
Base = declarative_base()

# Global engine and session maker
_engine: AsyncEngine | None = None
_async_session_maker: async_sessionmaker[AsyncSession] | None = None


def get_database_url() -> str:
    """Get async database URL"""
    settings = get_settings()

    # Convert SQLite URL to async version
    if settings.database_url.startswith("sqlite:///"):
        # Ensure data directory exists
        db_path = settings.database_url.replace("sqlite:///", "")
        if db_path.startswith("./"):
            db_path = db_path[2:]

        if settings.database_url.startswith("sqlite:///app/"):
            db_file = Path("/") / db_path
        else:
            db_file = Path(db_path)
        if not db_file.is_absolute():
            project_root = Path(__file__).parent.parent.parent.parent
            db_file = project_root / db_file
        db_file.parent.mkdir(parents=True, exist_ok=True)

        # Use aiosqlite for async support
        return f"sqlite+aiosqlite:///{db_file}"

    return settings.database_url


def init_engine() -> AsyncEngine:
    """Initialize database engine"""
    global _engine

    if _engine is None:
        settings = get_settings()
        database_url = get_database_url()

        # SQLite-specific configuration
        connect_args = {}
        if "sqlite" in database_url:
            connect_args = {"check_same_thread": False}

        _engine = create_async_engine(
            database_url,
            echo=settings.database_echo,
            future=True,
            poolclass=NullPool if "sqlite" in database_url else None,
            connect_args=connect_args,
        )

    return _engine


def get_session_maker() -> async_sessionmaker[AsyncSession]:
    """Get async session maker"""
    global _async_session_maker

    if _async_session_maker is None:
        engine = init_engine()
        _async_session_maker = async_sessionmaker(
            engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autocommit=False,
            autoflush=False,
        )

    return _async_session_maker


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency for getting database session"""
    session_maker = get_session_maker()
    async with session_maker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


@asynccontextmanager
async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Context manager for database sessions"""
    session_maker = get_session_maker()
    async with session_maker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


def _get_sqlite_schema_lock_path(database_url: str) -> Path | None:
    """Return a sidecar lock path for sqlite schema initialization."""
    prefixes = ("sqlite+aiosqlite:///", "sqlite:///")
    for prefix in prefixes:
        if database_url.startswith(prefix):
            db_path = database_url.replace(prefix, "", 1)
            return Path(db_path + ".schema.lock")
    return None


def _sqlite_schema_lock(database_url: str):
    """Serialize sqlite schema initialization across multiple workers."""
    lock_path = _get_sqlite_schema_lock_path(database_url)
    if lock_path is None:
        return nullcontext()

    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock_file = lock_path.open("w")
    fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)

    class _LockHandle:
        def __enter__(self):
            return lock_file

        def __exit__(self, exc_type, exc, tb):
            try:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
            finally:
                lock_file.close()
            return False

    return _LockHandle()


async def create_tables():
    """Create all database tables"""
    from backend.app.models import trip_models

    database_url = get_database_url()
    engine = init_engine()
    with _sqlite_schema_lock(database_url):
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    print("✅ Database tables created successfully")


async def drop_tables():
    """Drop all database tables (use with caution)"""
    engine = init_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    print("⚠️  Database tables dropped")


async def close_db_connections():
    """Close all database connections"""
    global _engine

    if _engine is not None:
        await _engine.dispose()
        _engine = None
        print("✅ Database connections closed")
