
import asyncio
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from dms.core.config import settings
from dms.models.document_version import DocumentVersion, DocumentVersionStatus
from dms.models.ingestion_job import IngestionJob, IngestionJobStatus
from dms.models.outbox_event import OutboxEvent, OutboxEventStatus

from dms.models.document import Document
from dms.models.document_chunk import DocumentChunk

JOB_ID = uuid.UUID("524b70f7-8248-4123-a9d0-73c5d6cb9578")


async def main():
    engine = create_async_engine(settings.DATABASE_URL)
    Session = async_sessionmaker(engine, expire_on_commit=False)

    async with Session() as db:
        result = await db.execute(
            select(IngestionJob)
            .where(IngestionJob.id == JOB_ID)
            .with_for_update()
        )
        job = result.scalar_one()

        version_result = await db.execute(
            select(DocumentVersion)
            .where(DocumentVersion.id == job.document_version_id)
            .with_for_update()
        )
        version = version_result.scalar_one()

        if job.status != IngestionJobStatus.COMPLETED:
            raise RuntimeError("Test requires a completed job.")

        original_key = version.storage_key

        version.storage_key = f"failure-test/{uuid.uuid4()}/missing.pdf"
        version.status = DocumentVersionStatus.PROCESSING

        job.status = IngestionJobStatus.PENDING
        job.attempt_number = 1
        job.started_at = None
        job.completed_at = None
        job.heartbeat_at = None
        job.lease_expires_at = None
        job.error_message = None
        job.error_code = None

        event = OutboxEvent(
            event_type="ingestion.requested",
            aggregate_type="ingestion_job",
            aggregate_id=job.id,
            deduplication_key=f"failure-test:{job.id}:{uuid.uuid4()}",
            payload={"job_id": str(job.id)},
            status=OutboxEventStatus.PENDING,
            available_at=datetime.now(timezone.utc),
        )

        db.add(event)
        await db.commit()

        print("Failure test queued.")
        print("Job ID:", job.id)
        print("Original S3 key:", original_key)
        print("Temporary missing S3 key:", version.storage_key)
        print("Outbox event:", event.id)


    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
