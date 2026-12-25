
"""Verify that completed jobs are not processed again."""

import asyncio
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from dms.core.config import settings
from dms.models.ingestion_job import IngestionJob, IngestionJobStatus
from dms.tasks.ingestion import _process_ingestion


async def main():
    engine = create_async_engine(settings.DATABASE_URL, pool_pre_ping=True)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    try:
        async with factory() as db:
            result = await db.execute(
                select(IngestionJob)
                .where(IngestionJob.status == IngestionJobStatus.COMPLETED)
                .limit(1)
            )
            job = result.scalar_one()
            job_id = str(job.id)

        first = await _process_ingestion(job_id)
        second = await _process_ingestion(job_id)

        print("First delivery:", first)
        print("Second delivery:", second)

        assert first["status"] == "completed"
        assert second["status"] == "completed"
        assert second["skipped"] is True

    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
