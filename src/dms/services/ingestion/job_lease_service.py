"""Manage ingestion worker leases."""

from datetime import datetime, timedelta, timezone
import uuid
import logging
from uuid import UUID

from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession

from dms.models.document_version import DocumentVersion, DocumentVersionStatus
from dms.models.ingestion_job import IngestionJob, IngestionJobStatus
import asyncio
from sqlalchemy.ext.asyncio import async_sessionmaker

from dms.models.outbox_event import OutboxEvent, OutboxEventStatus

class LeaseLostError(Exception):
    """Raised when a worker loses ownership of its job lease."""

logger = logging.getLogger(__name__)

class JobLeaseService:
    def __init__(
        self,
        lease_duration_seconds: int = 300,
    ):
        self.lease_duration = timedelta(seconds=lease_duration_seconds)

    @staticmethod
    def _now() -> datetime:
        return datetime.now(timezone.utc)

    async def claim_job(
        self,
        db: AsyncSession,
        job_id: uuid.UUID,
    ) -> tuple[IngestionJob, DocumentVersion]:
        """Atomically claim a pending job."""

        job_result = await db.execute(
            select(IngestionJob)
            .where(IngestionJob.id == job_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        job = job_result.scalar_one_or_none()

        if job is None:
            raise ValueError(f"Ingestion job {job_id} not found.")

        if job.status != IngestionJobStatus.PENDING:
            raise ValueError(
                f"Cannot process ingestion job {job_id}: job is not pending."
            )

        version_result = await db.execute(
            select(DocumentVersion)
            .where(DocumentVersion.id == job.document_version_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        version = version_result.scalar_one_or_none()

        if version is None:
            raise ValueError(
                f"Document version {job.document_version_id} not found."
            )

        active_result = await db.execute(
            select(IngestionJob.id).where(
                IngestionJob.document_version_id == version.id,
                IngestionJob.status == IngestionJobStatus.PROCESSING,
                IngestionJob.id != job.id,
            )
        )

        if active_result.scalar_one_or_none() is not None:
            raise ValueError(
                f"Document version {version.id} is already being processed."
            )

        now = self._now()

        job.status = IngestionJobStatus.PROCESSING
        job.started_at = now
        job.heartbeat_at = now
        job.lease_expires_at = now + self.lease_duration
        job.completed_at = None
        job.error_message = None
        job.error_code = None

        version.status = version.status.__class__("processing")

        await db.commit()

        return job, version

    async def heartbeat(
        self,
        db: AsyncSession,
        job_id: uuid.UUID,
    ) -> datetime:
        """Renew a lease only while the current lease is still valid."""

        now = self._now()

        result = await db.execute(
            select(IngestionJob)
            .where(
                IngestionJob.id == job_id,
                IngestionJob.status == IngestionJobStatus.PROCESSING,
                IngestionJob.lease_expires_at > now,
            )
            .with_for_update()
        )
        job = result.scalar_one_or_none()

        if job is None:
            raise LeaseLostError(
                f"Worker lease for ingestion job {job_id} has expired or been lost."
            )

        job.heartbeat_at = now
        job.lease_expires_at = now + self.lease_duration

        await db.commit()
        return job.lease_expires_at
    
    async def recover_expired_jobs(
        self,
        db,
        batch_size: int = 50,
        max_attempts: int = 3,
    ) -> int:
        """Recover expired ingestion leases and enqueue retries atomically."""
    
        now = datetime.now(timezone.utc)
    
        result = await db.execute(
            select(IngestionJob)
            .where(
                IngestionJob.status == IngestionJobStatus.PROCESSING,
                IngestionJob.lease_expires_at.is_not(None),
                IngestionJob.lease_expires_at <= now,
            )
            .order_by(IngestionJob.lease_expires_at)
            .limit(batch_size)
            .with_for_update(skip_locked=True)
        )
    
        jobs = result.scalars().all()
        recovered_count = 0
    
        try:
            for job in jobs:
                version_result = await db.execute(
                    select(DocumentVersion)
                    .where(
                        DocumentVersion.id == job.document_version_id
                    )
                    .with_for_update()
                )
                version = version_result.scalar_one_or_none()
    
                if version is None:
                    job.status = IngestionJobStatus.FAILED
                    job.error_message = "Document version not found during lease recovery."
                    job.error_code = "VERSION_NOT_FOUND"
                    job.completed_at = now
                    job.heartbeat_at = None
                    job.lease_expires_at = None
                    continue
    
                next_attempt = job.attempt_number + 1
    
                if next_attempt >= max_attempts:
                    job.status = IngestionJobStatus.FAILED
                    job.error_message = "Maximum ingestion attempts reached after worker lease expiry."
                    job.error_code = "MAX_ATTEMPTS_EXCEEDED"
                    job.completed_at = now
                    job.heartbeat_at = None
                    job.lease_expires_at = None
                    version.status = DocumentVersionStatus.FAILED
                    continue
    
                job.status = IngestionJobStatus.PENDING
                job.attempt_number = next_attempt
                job.started_at = None
                job.completed_at = None
                job.heartbeat_at = None
                job.lease_expires_at = None
                job.error_message = None
                job.error_code = None
    
                version.status = DocumentVersionStatus.PROCESSING
    
                db.add(
                    OutboxEvent(
                        id=uuid.uuid4(),
                        event_type="ingestion.requested",
                        aggregate_type="ingestion_job",
                        aggregate_id=job.id,
                        deduplication_key=(
                            f"ingestion.requested:{job.id}:attempt:{next_attempt}"
                        ),
                        payload={"job_id": str(job.id)},
                        status=OutboxEventStatus.PENDING,
                        available_at=now,
                    )
                )
    
                recovered_count += 1
    
            await db.commit()
            return recovered_count
    
        except Exception:
            await db.rollback()
            raise


    async def heartbeat_loop(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        job_id: UUID,
        stop_event: asyncio.Event,
        interval_seconds: int = 60,
    ) -> None:
        """Renew a processing job lease until stopped or ownership is lost."""
    
        while not stop_event.is_set():
            try:
                await asyncio.wait_for(
                    stop_event.wait(),
                    timeout=interval_seconds,
                )
                break
            except asyncio.TimeoutError:
                pass
    
            try:
                async with session_factory() as db:
                    renewed = await self.heartbeat(db, job_id)
    
                if not renewed:
                    logger.error("Job lease lost: %s", job_id)
                    return
    
            except Exception:
                logger.exception("Heartbeat failed for job %s", job_id)
                return