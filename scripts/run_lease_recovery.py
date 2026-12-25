
import asyncio
import logging
import signal

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from dms.core.config import settings
from dms.services.ingestion.job_lease_service import JobLeaseService

from dms.models.document import Document
from dms.models.document_version import DocumentVersion
from dms.models.document_chunk import DocumentChunk
from dms.models.ingestion_job import IngestionJob
from dms.models.outbox_event import OutboxEvent

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

logger = logging.getLogger(__name__)

POLL_INTERVAL_SECONDS = 30
BATCH_SIZE = 50


async def main():
    engine = create_async_engine(
        settings.DATABASE_URL,
        pool_pre_ping=True,
    )
    session_factory = async_sessionmaker(
        engine,
        expire_on_commit=False,
    )

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            pass

    logger.info("Lease recovery runner started")

    try:
        while not stop_event.is_set():
            try:
                async with session_factory() as db:
                    recovered = await JobLeaseService().recover_expired_jobs(
                        db,
                        batch_size=BATCH_SIZE,
                    )

                if recovered:
                    logger.info("Recovered and queued %s jobs", recovered)

            except Exception:
                logger.exception("Lease recovery cycle failed")

            try:
                await asyncio.wait_for(
                    stop_event.wait(),
                    timeout=POLL_INTERVAL_SECONDS,
                )
            except asyncio.TimeoutError:
                pass

    finally:
        await engine.dispose()
        logger.info("Lease recovery runner stopped")


if __name__ == "__main__":
    asyncio.run(main())
