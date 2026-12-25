
"""Reliable database operations for transactional outbox events."""

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from dms.models.outbox_event import OutboxEvent, OutboxEventStatus


class OutboxClaimLostError(RuntimeError):
    """Raised when an event is no longer owned by the caller."""


class OutboxRepository:
    """Claim, publish and retry outbox events."""

    def __init__(
        self,
        max_attempts: int = 8,
        base_retry_seconds: int = 5,
        max_retry_seconds: int = 3600,
        stale_after_seconds: int = 300,
    ):
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")

        self.max_attempts = max_attempts
        self.base_retry_seconds = base_retry_seconds
        self.max_retry_seconds = max_retry_seconds
        self.stale_after_seconds = stale_after_seconds

    @staticmethod
    def _now() -> datetime:
        return datetime.now(timezone.utc)

    def _retry_delay(self, attempts: int) -> int:
        delay = self.base_retry_seconds * (2 ** max(0, attempts - 1))
        return min(delay, self.max_retry_seconds)

    async def claim_events(
        self,
        db: AsyncSession,
        batch_size: int = 20,
    ) -> list[OutboxEvent]:
        """Claim available events using row-level locking."""

        if batch_size < 1:
            raise ValueError("batch_size must be positive")

        now = self._now()
        stale_before = now - timedelta(
            seconds=self.stale_after_seconds
        )

        statement = (
            select(OutboxEvent)
            .where(
                or_(
                    (
                        (OutboxEvent.status == OutboxEventStatus.PENDING)
                        & (OutboxEvent.available_at <= now)
                    ),
                    (
                        (OutboxEvent.status == OutboxEventStatus.PROCESSING)
                        & (
                            (OutboxEvent.locked_at <= stale_before)
                            | OutboxEvent.locked_at.is_(None)
                        )
                    ),
                )
            )
            .order_by(OutboxEvent.created_at.asc())
            .limit(batch_size)
            .with_for_update(skip_locked=True)
        )

        try:
            result = await db.execute(statement)
            candidates = list(result.scalars().all())

            claimed = []

            for event in candidates:
                if event.attempts >= self.max_attempts:
                    event.status = OutboxEventStatus.FAILED
                    event.claim_token = None
                    event.locked_at = None
                    event.last_error = (
                        event.last_error
                        or "Maximum outbox delivery attempts exceeded."
                    )
                    continue

                event.status = OutboxEventStatus.PROCESSING
                event.locked_at = now
                event.claim_token = uuid.uuid4()
                event.attempts += 1

                claimed.append(event)

            await db.commit()
            return claimed

        except Exception:
            await db.rollback()
            raise

    async def mark_published(
        self,
        db: AsyncSession,
        event_id: uuid.UUID,
        claim_token: uuid.UUID,
    ) -> None:
        """Mark an event published only if the caller owns its claim."""

        try:
            result = await db.execute(
                select(OutboxEvent)
                .where(
                    OutboxEvent.id == event_id,
                    OutboxEvent.status == OutboxEventStatus.PROCESSING,
                    OutboxEvent.claim_token == claim_token,
                )
                .with_for_update()
            )

            event = result.scalar_one_or_none()

            if event is None:
                raise OutboxClaimLostError(
                    f"Claim lost for outbox event {event_id}"
                )

            event.status = OutboxEventStatus.PUBLISHED
            event.published_at = self._now()
            event.locked_at = None
            event.claim_token = None
            event.last_error = None

            await db.commit()

        except Exception:
            await db.rollback()
            raise

    async def mark_failed(
        self,
        db: AsyncSession,
        event_id: uuid.UUID,
        claim_token: uuid.UUID,
        error: Exception,
    ) -> OutboxEventStatus:
        """Retry a failed delivery or mark it permanently failed."""

        try:
            result = await db.execute(
                select(OutboxEvent)
                .where(
                    OutboxEvent.id == event_id,
                    OutboxEvent.status == OutboxEventStatus.PROCESSING,
                    OutboxEvent.claim_token == claim_token,
                )
                .with_for_update()
            )

            event = result.scalar_one_or_none()

            if event is None:
                raise OutboxClaimLostError(
                    f"Claim lost for outbox event {event_id}"
                )

            event.last_error = str(error)[:4000]
            event.locked_at = None
            event.claim_token = None

            if event.attempts >= self.max_attempts:
                event.status = OutboxEventStatus.FAILED
            else:
                event.status = OutboxEventStatus.PENDING
                event.available_at = self._now() + timedelta(
                    seconds=self._retry_delay(event.attempts)
                )

            status = event.status
            await db.commit()

            return status

        except Exception:
            await db.rollback()
            raise
