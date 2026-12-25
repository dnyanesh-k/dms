
"""Orchestrate document ingestion from object storage to PostgreSQL."""

import asyncio
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from dms.models.document import Document
from dms.models.document_version import (
    DocumentVersion,
    DocumentVersionStatus,
)
from dms.models.ingestion_job import (
    IngestionJob,
    IngestionJobStatus,
)
from dms.services.embeddings.embedding_service import EmbeddingService
from dms.services.ingestion.chunk_persistence_service import (
    ChunkPersistenceService,
)
from dms.services.ingestion.chunking_service import ChunkingService
from dms.services.ingestion.job_lease_service import JobLeaseService
from dms.services.ingestion.parsers.factory import ParserFactory
from dms.services.storage import get_storage_backend


class JobLeaseLostError(RuntimeError):
    """Raised when a worker loses ownership of an ingestion job."""


class IngestionService:
    """Process an uploaded document version."""

    def __init__(
        self,
        storage=None,
        parser_factory=None,
        chunking_service=None,
        embedding_service=None,
        persistence_service=None,
    ):
        self.storage = storage or get_storage_backend()
        self.parser_factory = parser_factory or ParserFactory
        self.chunking_service = chunking_service or ChunkingService()
        self.embedding_service = embedding_service or EmbeddingService()
        self.persistence_service = (
            persistence_service or ChunkPersistenceService()
        )
        self.lease_service = JobLeaseService(lease_duration_seconds=300)

    async def _start_job(self, db: AsyncSession, job_id):
        """Claim a pending ingestion job."""
        return await self.lease_service.claim_job(db, job_id)

    async def _mark_failed(
        self,
        db: AsyncSession,
        job_id,
        error: Exception,
    ):
        """Record failure in a separate transaction."""
        await db.rollback()

        result = await db.execute(
            select(IngestionJob)
            .where(IngestionJob.id == job_id)
            .with_for_update()
        )
        job = result.scalar_one_or_none()

        if job is None or job.status != IngestionJobStatus.PROCESSING:
            return

        version = await db.get(
            DocumentVersion,
            job.document_version_id,
        )

        job.status = IngestionJobStatus.FAILED
        job.error_code = type(error).__name__[:100]
        job.error_message = str(error)
        job.heartbeat_at = None
        job.lease_expires_at = None
        job.completed_at = datetime.now(timezone.utc)

        if version and version.status == DocumentVersionStatus.PROCESSING:
            version.status = DocumentVersionStatus.FAILED

        await db.commit()

    async def _download_and_parse(self, version):
        """Download and parse a document from object storage."""
        content = await asyncio.to_thread(
            self.storage.download_file,
            version.storage_key,
        )

        if not content:
            raise ValueError("Downloaded document is empty.")

        suffix = Path(version.file_name).suffix.lower()

        with tempfile.TemporaryDirectory() as temp_dir:
            file_path = Path(temp_dir) / f"document{suffix}"
            file_path.write_bytes(content)

            parser = self.parser_factory.get_parser(str(file_path))

            return await asyncio.to_thread(
                parser.parse,
                str(file_path),
            )

    async def _activate_version(
        self,
        db: AsyncSession,
        job: IngestionJob,
        version: DocumentVersion,
    ):
        """Activate the new version and supersede the previous one."""
        document_result = await db.execute(
            select(Document)
            .where(Document.id == version.document_id)
            .with_for_update()
        )
        document = document_result.scalar_one_or_none()

        if document is None:
            raise LookupError(
                f"Document {version.document_id} not found."
            )

        active_result = await db.execute(
            select(DocumentVersion).where(
                DocumentVersion.document_id == version.document_id,
                DocumentVersion.status == DocumentVersionStatus.ACTIVE,
                DocumentVersion.id != version.id,
            )
        )

        for active_version in active_result.scalars():
            active_version.status = DocumentVersionStatus.SUPERSEDED

        version.status = DocumentVersionStatus.ACTIVE
        job.status = IngestionJobStatus.COMPLETED
        job.completed_at = datetime.now(timezone.utc)
        job.heartbeat_at = None
        job.lease_expires_at = None

    async def _process(
        self,
        db: AsyncSession,
        job: IngestionJob,
        version: DocumentVersion,
    ):
        """Execute the ingestion pipeline."""
        parsed_document = await self._download_and_parse(version)

        if not parsed_document.full_text.strip():
            raise ValueError("Document contains no extractable text.")

        chunks = await asyncio.to_thread(
            self.chunking_service.chunk_document,
            parsed_document,
        )

        if not chunks:
            raise ValueError("Document produced no chunks.")

        embedded_chunks = await asyncio.to_thread(
            self.embedding_service.embed_chunks,
            chunks,
        )

        if len(embedded_chunks) != len(chunks):
            raise ValueError("Embedding count does not match chunk count.")

        await self.persistence_service.persist_chunks(
            db,
            version.id,
            embedded_chunks,
        )

        await self._activate_version(db, job, version)
        await db.commit()

        return job

    async def process_job(self, db: AsyncSession, job_id):
        """Process a job while maintaining its worker lease."""
        job, version = await self._start_job(db, job_id)

        if job is None:
            return None

        session_factory = async_sessionmaker(
            bind=db.bind,
            expire_on_commit=False,
        )

        stop_event = asyncio.Event()

        processing_task = asyncio.create_task(
            self._process(db, job, version)
        )

        heartbeat_task = asyncio.create_task(
            self.lease_service.heartbeat_loop(
                session_factory=session_factory,
                job_id=job.id,
                stop_event=stop_event,
                interval_seconds=60,
            )
        )

        try:
            done, _ = await asyncio.wait(
                {processing_task, heartbeat_task},
                return_when=asyncio.FIRST_COMPLETED,
            )

            if heartbeat_task in done:
                await heartbeat_task
                raise JobLeaseLostError(
                    f"Heartbeat stopped unexpectedly for job {job_id}."
                )

            return await processing_task

        except JobLeaseLostError:
            processing_task.cancel()
            await asyncio.gather(
                processing_task,
                return_exceptions=True,
            )
            await db.rollback()
            raise

        except asyncio.CancelledError:
            processing_task.cancel()
            await asyncio.gather(
                processing_task,
                return_exceptions=True,
            )
            await db.rollback()
            raise

        except Exception as exc:
            await self._mark_failed(db, job_id, exc)
            raise

        finally:
            stop_event.set()

            if not heartbeat_task.done():
                await heartbeat_task

            if not processing_task.done():
                processing_task.cancel()
                await asyncio.gather(
                    processing_task,
                    return_exceptions=True,
                )
