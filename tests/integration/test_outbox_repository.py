
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from dms.models.outbox_event import OutboxEvent, OutboxEventStatus
from dms.services.outbox.outbox_repository import (
    OutboxClaimLostError,
    OutboxRepository,
)


async def create_event(db_session):
    event = OutboxEvent(
        event_type="ingestion.requested",
        aggregate_type="ingestion_job",
        aggregate_id=uuid.uuid4(),
        deduplication_key=f"test:{uuid.uuid4()}",
        payload={"job_id": str(uuid.uuid4())},
    )
    db_session.add(event)
    await db_session.commit()
    return event


@pytest.mark.asyncio
async def test_claim_pending_event(db_session):
    event = await create_event(db_session)

    repository = OutboxRepository()
    claimed = await repository.claim_events(db_session)

    assert len(claimed) == 1
    assert claimed[0].id == event.id
    assert claimed[0].status == OutboxEventStatus.PROCESSING
    assert claimed[0].attempts == 1
    assert claimed[0].claim_token is not None


@pytest.mark.asyncio
async def test_mark_published(db_session):
    event = await create_event(db_session)
    repository = OutboxRepository()

    claimed = await repository.claim_events(db_session)
    token = claimed[0].claim_token

    await repository.mark_published(db_session, event.id, token)

    await db_session.refresh(event)

    assert event.status == OutboxEventStatus.PUBLISHED
    assert event.published_at is not None
    assert event.claim_token is None


@pytest.mark.asyncio
async def test_failed_event_is_scheduled_for_retry(db_session):
    event = await create_event(db_session)
    repository = OutboxRepository(base_retry_seconds=5)

    claimed = await repository.claim_events(db_session)

    status = await repository.mark_failed(
        db_session,
        event.id,
        claimed[0].claim_token,
        RuntimeError("Broker unavailable"),
    )

    await db_session.refresh(event)

    assert status == OutboxEventStatus.PENDING
    assert event.status == OutboxEventStatus.PENDING
    assert event.last_error == "Broker unavailable"
    assert event.available_at > datetime.now(timezone.utc)


@pytest.mark.asyncio
async def test_stale_claim_cannot_publish(db_session):
    event = await create_event(db_session)
    repository = OutboxRepository(stale_after_seconds=1)

    first_claim = await repository.claim_events(db_session)
    old_token = first_claim[0].claim_token

    event.locked_at = datetime.now(timezone.utc) - timedelta(minutes=10)
    await db_session.commit()

    second_claim = await repository.claim_events(db_session)
    new_token = second_claim[0].claim_token

    assert new_token != old_token

    with pytest.raises(OutboxClaimLostError):
        await repository.mark_published(
            db_session,
            event.id,
            old_token,
        )
