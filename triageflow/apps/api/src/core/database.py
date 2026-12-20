"""Database connection and session factory using SQLAlchemy 2.0 AsyncIO."""

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from apps.api.src.core.config import settings

# Configure async engine with high-concurrency connection pool
engine_kwargs: dict = {
    "echo": False,
    "future": True,
    "pool_pre_ping": True,
    "pool_size": 25,
    "max_overflow": 25,
}

if "sqlite" in settings.DATABASE_URL:
    engine_kwargs["connect_args"] = {"timeout": 30}

engine = create_async_engine(
    settings.DATABASE_URL,
    **engine_kwargs,
)

# Async session factory
AsyncSessionFactory = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


class Base(DeclarativeBase):
    """Base model class for all SQLAlchemy declarative entities."""


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding an async database session."""
    async with AsyncSessionFactory() as session:
        try:
            yield session
        finally:
            await session.close()
