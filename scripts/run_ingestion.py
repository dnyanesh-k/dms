
import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from dms.core.config import settings
from dms.models.ingestion_job import IngestionJob, IngestionJobStatus
from dms.services.ingestion.ingestion_service import IngestionService


async def main():
    engine = create_async_engine(
        settings.DATABASE_URL,
        pool_pre_ping=True,
    )

    session_factory = async_sessionmaker(
        engine,
        expire_on_commit=False,
    )

    try:
        async with session_factory() as db:
            result = await db.execute(
                select(IngestionJob)
                .where(IngestionJob.status == IngestionJobStatus.PENDING)
                .order_by(IngestionJob.created_at.asc())
                .limit(1)
            )

            job = result.scalar_one_or_none()

            if job is None:
                print("No pending ingestion jobs found.")
                return

            print(f"Starting ingestion: {job.id}")

            service = IngestionService()
            completed_job = await service.process_job(db, job.id)

            print(f"Job status: {completed_job.status.value}")
            print(f"Job ID: {completed_job.id}")

    except Exception as exc:
        print(f"Ingestion failed: {type(exc).__name__}: {exc}")
        raise

    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
