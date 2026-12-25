
"""Publish claimed outbox events to Celery."""

import logging

from sqlalchemy.ext.asyncio import AsyncSession

from dms.services.outbox.outbox_repository import OutboxRepository
from dms.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


class OutboxDispatcher:
    def __init__(self, repository=None):
        self.repository = repository or OutboxRepository()

    async def dispatch_batch(
        self,
        db: AsyncSession,
        batch_size: int = 20,
    ) -> int:
        events = await self.repository.claim_events(
            db,
            batch_size=batch_size,
        )

        published = 0

        for event in events:
            event_id = event.id
            claim_token = event.claim_token
            job_id = event.payload["job_id"]

            try:
                celery_app.send_task(
                    "dms.tasks.ingestion.process_ingestion",
                    args=[job_id],
                    task_id=str(event_id),
                )

                await self.repository.mark_published(
                    db,
                    event_id,
                    claim_token,
                )

                published += 1

            except Exception as exc:
                logger.exception(
                    "Failed to dispatch outbox event %s",
                    event_id,
                )

                await self.repository.mark_failed(
                    db,
                    event_id,
                    claim_token,
                    exc,
                )

        return published
