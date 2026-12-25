
"""Poll PostgreSQL outbox and dispatch events."""

import asyncio

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from dms.core.config import settings
from dms.services.outbox.outbox_dispatcher import OutboxDispatcher


async def main():
    engine = create_async_engine(
        settings.DATABASE_URL,
        pool_pre_ping=True,
    )

    session_factory = async_sessionmaker(
        engine,
        expire_on_commit=False,
    )

    dispatcher = OutboxDispatcher()

    try:
        while True:
            async with session_factory() as db:
                count = await dispatcher.dispatch_batch(db)

            if count:
                print(f"Dispatched {count} event(s)")

            await asyncio.sleep(5)

    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
