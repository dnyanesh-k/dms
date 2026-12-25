
import pytest_asyncio

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from dms.core.config import settings
from dms.models.base import Base

# Import all models so they are registered in Base.metadata.
from dms.models.document import Document
from dms.models.document_version import DocumentVersion
from dms.models.ingestion_job import IngestionJob
from dms.models.document_chunk import DocumentChunk
from dms.models.outbox_event import OutboxEvent

from dms.services.storage import get_storage_backend

@pytest_asyncio.fixture
async def db_engine():
    """Create an isolated database schema for each test."""

    if not settings.TEST_DATABASE_URL:
        raise RuntimeError("TEST_DATABASE_URL is not configured.")

    engine = create_async_engine(
        settings.TEST_DATABASE_URL,
        pool_pre_ping=True,
    )

    async with engine.begin() as connection:
        await connection.execute(
            text("CREATE EXTENSION IF NOT EXISTS vector")
        )
        await connection.run_sync(Base.metadata.create_all)

    yield engine

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)

    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(db_engine):
    """Provide an async database session."""

    session_factory = async_sessionmaker(
        bind=db_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
        autocommit=False,
    )

    async with session_factory() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture
def storage():
    """Provide the configured object storage backend."""

    return get_storage_backend()
