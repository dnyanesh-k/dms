import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.ext.asyncio import async_engine_from_config
from sqlalchemy import pool, text
from pgvector.sqlalchemy import Vector

from dms.core.config import settings
from dms.models.base import Base

# Import all models so SQLAlchemy registers their tables
# in Base.metadata before Alembic compares the schema.
from dms.models.document import Document
from dms.models.document_version import DocumentVersion
from dms.models.ingestion_job import IngestionJob
from dms.models.document_chunk import DocumentChunk
from dms.models.outbox_event import OutboxEvent

# Alembic configuration
config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


# SQLAlchemy metadata
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations without creating a database connection."""

    context.configure(
        url=settings.DATABASE_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        render_item=render_item,
        autogenerate_plugins=[
            "alembic.autogenerate.*",
            "alembic.ext.checkconstraint_byname",
        ],
    )

    with context.begin_transaction():
        #  # Ensure pgvector is available before schema migrations.
        # connection.execute(
        #     text("CREATE EXTENSION IF NOT EXISTS vector")
        # )
        context.run_migrations()


def do_run_migrations(connection) -> None:
    """Configure and execute migrations using a synchronous connection."""

    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        render_item=render_item,
        autogenerate_plugins=[
            "alembic.autogenerate.*",
            "alembic.ext.checkconstraint_byname",
        ],
    )

    with context.begin_transaction():
        # Ensure pgvector is available before schema migrations.
        connection.execute(
            text("CREATE EXTENSION IF NOT EXISTS vector")
        )
        context.run_migrations()


async def run_async_migrations() -> None:
    """Create an async engine and run migrations."""

    configuration = config.get_section(
        config.config_ini_section
    )

    configuration["sqlalchemy.url"] = settings.DATABASE_URL

    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations using an async database connection."""

    asyncio.run(run_async_migrations())


def render_item(type_, obj, autogen_context):
    """Render pgvector types correctly in generated migrations."""

    if type_ == "type" and isinstance(obj, Vector):
        autogen_context.imports.add(
            "from pgvector.sqlalchemy import Vector"
        )
        return f"Vector({obj.dim})"

    return False


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
