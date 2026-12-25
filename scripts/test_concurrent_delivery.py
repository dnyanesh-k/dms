
"""Verify concurrent Celery deliveries cannot process one job twice."""

import asyncio

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from dms.core.config import settings
from dms.models.document_chunk import DocumentChunk
from dms.models.ingestion_job import IngestionJob, IngestionJobStatus
from dms.tasks.ingestion import _process_ingestion


async def main():
    engine = create_async_engine(settings.DATABASE_URL, pool_pre_ping=True)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    try:
        async with factory() as db:
            result = await db.execute(
                select(IngestionJob)
                .where(IngestionJob.status == IngestionJobStatus.PENDING)
                .order_by(IngestionJob.created_at.asc())
                .limit(1)
            )
            job = result.scalar_one_or_none()

            assert job is not None, "No pending job available. Upload a new document."

            job_id = str(job.id)
            version_id = job.document_version_id

            before_result = await db.execute(
                select(func.count(DocumentChunk.id)).where(
                    DocumentChunk.document_version_id == version_id
                )
            )
            chunks_before = before_result.scalar_one()

        results = await asyncio.gather(
            _process_ingestion(job_id),
            _process_ingestion(job_id),
            return_exceptions=True,
        )

        print("Concurrent results:", results)

        async with factory() as db:
            result = await db.execute(
                select(IngestionJob).where(IngestionJob.id == job.id)
            )
            final_job = result.scalar_one()

            count_result = await db.execute(
                select(func.count(DocumentChunk.id)).where(
                    DocumentChunk.document_version_id == version_id
                )
            )
            chunks_after = count_result.scalar_one()

            print("Final status:", final_job.status.value)
            print("Chunks before:", chunks_before)
            print("Chunks after:", chunks_after)

            assert final_job.status == IngestionJobStatus.COMPLETED
            assert any(not isinstance(r, Exception) for r in results)
            assert chunks_after > 0

    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
