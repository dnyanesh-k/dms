from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from trust_ai.core.config import settings


def create_database_engine():

    return create_async_engine(
        settings.DATABASE_URL,

        # Connection pooling
        pool_size=settings.DB_POOL_SIZE,
        max_overflow=settings.DB_MAX_OVERFLOW,
        pool_timeout=settings.DB_POOL_TIMEOUT,
        pool_recycle=settings.DB_POOL_RECYCLE,

        # Connection health check
        pool_pre_ping=True,

        # SQL logging
        echo=settings.DEBUG,
    )


def create_session_factory(engine):

    return async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
        autocommit=False,
    )