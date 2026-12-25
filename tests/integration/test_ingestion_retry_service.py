
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from dms.models.document import Document, DocumentStatus
from dms.models.document_version import DocumentVersion, DocumentVersionStatus
from dms.models.ingestion_job import IngestionJob, IngestionJobStatus
from dms.models.outbox_event import OutboxEvent, OutboxEventStatus
from dms.services.ingestion.retry_service import IngestionRetryService


async def create_failed_job(db_session, attempt_number=1):
    document = Document(
        id=uuid.uuid4(),
        title="Retry test document",
        status=DocumentStatus.DRAFT,
    )
    db_session.add(document)
    await db_session.flush()

    version = DocumentVersion(
        id=uuid.uuid4(),
        document_id=document.id,
        version_number=1,
        file_name="retry.pdf",
        storage_key=f"test/{uuid.uuid4()}.pdf",
        mime_type="application/pdf",
        file_size_bytes=100,
        file_hash="a" * 64,
        status=DocumentVersionStatus.FAILED,
    )
    db_session.add(version)
    await db_session.flush()

    job = IngestionJob(
        id=uuid.uuid4(),
        document_version_id=version.id,
        status=IngestionJobStatus.FAILED,
        attempt_number=attempt_number,
        error_message="Temporary failure",
    )
    db_session.add(job)
    await db_session.commit()

    return job, version


@pytest.mark.asyncio
async def test_failed_job_is_rescheduled(db_session):
    job, version = await create_failed_job(db_session)

    result = await IngestionRetryService().schedule_retry(
        db_session,
        job.id,
    )

    await db_session.refresh(job)
    await db_session.refresh(version)

    event_result = await db_session.execute(
        select(OutboxEvent).where(
            OutboxEvent.aggregate_id == job.id,
            OutboxEvent.status == OutboxEventStatus.PENDING,
        )
    )
    event = event_result.scalar_one()

    assert result["scheduled"] is True
    assert job.status == IngestionJobStatus.PENDING
    assert job.attempt_number == 2
    assert version.status == DocumentVersionStatus.PROCESSING
    assert event.available_at >= (
        datetime.now(timezone.utc) + timedelta(seconds=29)
    )
    assert event.payload["job_id"] == str(job.id)


@pytest.mark.asyncio
async def test_max_attempts_prevents_retry(db_session):
    job, _ = await create_failed_job(db_session, attempt_number=3)

    result = await IngestionRetryService().schedule_retry(
        db_session,
        job.id,
    )

    assert result["scheduled"] is False
    assert result["status"] == "failed"

    event_result = await db_session.execute(
        select(OutboxEvent).where(
            OutboxEvent.aggregate_id == job.id
        )
    )
    assert event_result.scalars().all() == []
