
"""Verify database retry scheduling and Celery redispatch."""

import asyncio
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from dms.core.config import settings
from dms.models.ingestion_job import IngestionJob, IngestionJobStatus
from dms.models.outbox_event import OutboxEvent, OutboxEventStatus
from dms.services.ingestion.retry_service import IngestionRetryService
from dms.services.outbox.outbox_dispatcher import OutboxDispatcher
from dms.models.document import Document
from dms.models.document_version import DocumentVersion
from dms.models.document_chunk import DocumentChunk

async def main():
    engine = create_async_engine(settings.DATABASE_URL, pool_pre_ping=True)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    try:
        async with factory() as db:
            result = await db.execute(
                select(IngestionJob)
                .where(
                    IngestionJob.status == IngestionJobStatus.FAILED,
                    IngestionJob.attempt_number < 3,
                )
                .order_by(IngestionJob.created_at.desc())
                .limit(1)
            )
            job = result.scalar_one_or_none()

            if job is None:
                raise RuntimeError(
                    "No retryable failed job found. "
                    "Create a failed job before running this script."
                )

            job_id = job.id

            print("Testing job:", job_id)

            result = await IngestionRetryService().schedule_retry(
                db,
                job_id,
            )
            print("Retry scheduled:", result)

            assert result["scheduled"] is True

        # Make the retry event immediately available for this test.
        async with factory() as db:
            event_result = await db.execute(
                select(OutboxEvent)
                .where(
                    OutboxEvent.aggregate_id == job_id,
                    OutboxEvent.status == OutboxEventStatus.PENDING,
                )
                .order_by(OutboxEvent.created_at.desc())
                .limit(1)
            )
            event = event_result.scalar_one()

            event.available_at = datetime.now(timezone.utc)
            await db.commit()

        async with factory() as db:
            dispatched = await OutboxDispatcher().dispatch_batch(
                db,
                batch_size=10,
            )

        print("Dispatched:", dispatched)
        assert dispatched >= 1

        print("Waiting for Celery worker to process the retry...")

        for _ in range(60):
            await asyncio.sleep(2)

            async with factory() as db:
                result = await db.execute(
                    select(IngestionJob).where(IngestionJob.id == job_id)
                )
                current_job = result.scalar_one()

                print("Current status:", current_job.status.value)

                if current_job.status in (
                    IngestionJobStatus.COMPLETED,
                    IngestionJobStatus.FAILED,
                ):
                    break

        assert current_job.status == IngestionJobStatus.COMPLETED

        print("Retry workflow completed successfully.")

    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
