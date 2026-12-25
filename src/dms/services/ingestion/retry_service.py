
"""Schedule failed ingestion jobs for another attempt."""

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from dms.models.document_version import DocumentVersion, DocumentVersionStatus
from dms.models.ingestion_job import IngestionJob, IngestionJobStatus
from dms.models.outbox_event import OutboxEvent, OutboxEventStatus


class IngestionRetryService:
    def __init__(self, max_attempts: int = 3, base_delay_seconds: int = 30):
        self.max_attempts = max_attempts
        self.base_delay_seconds = base_delay_seconds

    async def schedule_retry(
        self,
        db: AsyncSession,
        job_id: uuid.UUID,
    ) -> dict:
        """Reschedule a failed job through the transactional outbox."""

        try:
            result = await db.execute(
                select(IngestionJob)
                .where(IngestionJob.id == job_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            job = result.scalar_one_or_none()

            if job is None:
                raise ValueError(f"Ingestion job {job_id} not found.")

            if job.status != IngestionJobStatus.FAILED:
                # await db.rollback()
                return {
                    "job_id": str(job_id),
                    "status": job.status.value,
                    "scheduled": False,
                }

            if job.attempt_number >= self.max_attempts:
                # await db.rollback()
                return {
                    "job_id": str(job_id),
                    "status": "failed",
                    "scheduled": False,
                    "reason": "Maximum ingestion attempts reached.",
                }

            version_result = await db.execute(
                select(DocumentVersion)
                .where(DocumentVersion.id == job.document_version_id)
                .with_for_update()
            )
            version = version_result.scalar_one_or_none()

            if version is None:
                raise ValueError(
                    f"Document version {job.document_version_id} not found."
                )

            next_attempt = job.attempt_number + 1
            delay = self.base_delay_seconds * (2 ** (job.attempt_number - 1))
            now = datetime.now(timezone.utc)

            job.status = IngestionJobStatus.PENDING
            job.attempt_number = next_attempt
            job.started_at = None
            job.completed_at = None
            job.heartbeat_at = None
            job.lease_expires_at = None

            version.status = DocumentVersionStatus.PROCESSING

            event_id = uuid.uuid4()
            db.add(
                OutboxEvent(
                    id=event_id,
                    event_type="ingestion.requested",
                    aggregate_type="ingestion_job",
                    aggregate_id=job.id,
                    deduplication_key=(
                        f"ingestion.requested:{job.id}:attempt:{next_attempt}"
                    ),
                    payload={"job_id": str(job.id)},
                    status=OutboxEventStatus.PENDING,
                    attempts=0,
                    available_at=now + timedelta(seconds=delay),
                )
            )

            await db.commit()

            return {
                "job_id": str(job_id),
                "status": "pending",
                "scheduled": True,
                "attempt_number": next_attempt,
                "retry_delay_seconds": delay,
                "outbox_event_id": str(event_id),
            }

        except Exception:
            await db.rollback()
            raise
