
"""Celery ingestion tasks with duplicate protection and DB-managed retries."""

import asyncio
import logging
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from dms.core.config import settings
from dms.models.ingestion_job import IngestionJob, IngestionJobStatus
from dms.services.ingestion.ingestion_service import IngestionService
from dms.services.ingestion.retry_service import IngestionRetryService
from dms.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


async def _process_ingestion(job_id: str) -> dict:
    engine = create_async_engine(
        settings.DATABASE_URL,
        pool_pre_ping=True,
    )
    session_factory = async_sessionmaker(
        engine,
        expire_on_commit=False,
    )

    try:
        job_uuid = uuid.UUID(job_id)
        failure = None
        response = None

        async with session_factory() as db:
            result = await db.execute(
                select(IngestionJob).where(IngestionJob.id == job_uuid)
            )
            job = result.scalar_one_or_none()

            if job is None:
                return {"job_id": job_id, "status": "not_found"}

            if job.status != IngestionJobStatus.PENDING:
                return {
                    "job_id": job_id,
                    "status": job.status.value,
                    "skipped": True,
                }

            try:
                job = await IngestionService().process_job(db, job_uuid)

                if job.status == IngestionJobStatus.FAILED:
                    failure = job.error_message or "Ingestion failed."

                else:
                    response = {
                        "job_id": str(job.id),
                        "status": job.status.value,
                        "skipped": False,
                    }

            except Exception as exc:
                logger.exception("Ingestion failed for job %s", job_id)
                await db.rollback()
                failure = str(exc)

        if failure is not None:
            async with session_factory() as db:
                retry_result = await IngestionRetryService().schedule_retry(
                    db,
                    job_uuid,
                )

            return {
                **retry_result,
                "error": failure,
            }

        return response

    finally:
        await engine.dispose()


@celery_app.task(
    bind=True,
    name="dms.tasks.ingestion.process_ingestion",
)
def process_ingestion(self, job_id: str):
    return asyncio.run(_process_ingestion(job_id))
