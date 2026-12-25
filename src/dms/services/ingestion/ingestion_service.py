
"""Orchestrate document ingestion from object storage to PostgreSQL."""

import asyncio
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from dms.models.document import Document
from dms.models.document_chunk import DocumentChunk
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
from dms.services.ingestion.parsers.factory import ParserFactory
from dms.services.storage import get_storage_backend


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

    async def _start_job(self, db: AsyncSession, job_id):
        """Lock the job and mark it as processing."""
        result = await db.execute(
            select(IngestionJob)
            .where(IngestionJob.id == job_id)
            .with_for_update()
        )
        job = result.scalar_one_or_none()

        if job is None:
            raise LookupError(f"Ingestion job {job_id} not found.")

        if job.status != IngestionJobStatus.PENDING:
            raise ValueError(
                f"Cannot process a job with status '{job.status.value}'."
            )

        version = await db.get(DocumentVersion, job.document_version_id)

        if version is None:
            raise LookupError(
                f"Document version {job.document_version_id} not found."
            )

        if version.status not in (
            DocumentVersionStatus.DRAFT,
            DocumentVersionStatus.PROCESSING,
        ):
            raise ValueError(
                f"Cannot ingest a version with status "
                f"'{version.status.value}'."
            )

        job.status = IngestionJobStatus.PROCESSING
        job.started_at = datetime.now(timezone.utc)
        job.error_code = None
        job.error_message = None

        version.status = DocumentVersionStatus.PROCESSING

        await db.commit()

        return job, version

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

        if job is None or job.status == IngestionJobStatus.COMPLETED:
            return

        version = await db.get(DocumentVersion, job.document_version_id)

        job.status = IngestionJobStatus.FAILED
        job.error_code = type(error).__name__[:100]
        job.error_message = str(error)

        if version and version.status in (
            DocumentVersionStatus.DRAFT,
            DocumentVersionStatus.PROCESSING,
        ):
            version.status = DocumentVersionStatus.FAILED

        await db.commit()

    async def _download_and_parse(self, version):
        """Download the original file and parse it using a temporary file."""
        content = await asyncio.to_thread(
            self.storage.download_file,
            version.storage_key,
        )

        if not content:
            raise ValueError("Downloaded document is empty.")

        suffix = Path(version.file_name).suffix.lower()

        with tempfile.NamedTemporaryFile(
            suffix=suffix,
            delete=True,
        ) as temporary_file:
            temporary_file.write(content)
            temporary_file.flush()

            parser = self.parser_factory.get_parser(
                temporary_file.name
            )

            return await asyncio.to_thread(
                parser.parse,
                temporary_file.name,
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

    async def process_job(
        self,
        db: AsyncSession,
        job_id,
    ) -> IngestionJob:
        """Run the complete document ingestion pipeline."""
        job, version = await self._start_job(db, job_id)

        try:
            parsed_document = await self._download_and_parse(version)

            if not parsed_document.full_text.strip():
                raise ValueError(
                    "No extractable text found in the document."
                )

            chunks = await asyncio.to_thread(
                self.chunking_service.chunk_document,
                parsed_document,
            )

            if not chunks:
                raise ValueError(
                    "Document processing produced no chunks."
                )

            embedded_chunks = await asyncio.to_thread(
                self.embedding_service.embed_chunks,
                chunks,
            )

            if len(embedded_chunks) != len(chunks):
                raise ValueError(
                    "Embedding service returned an unexpected "
                    "number of results."
                )

            await self.persistence_service.persist_chunks(
                db,
                version.id,
                embedded_chunks,
            )

            await self._activate_version(db, job, version)

            await db.commit()

            return job

        except Exception as error:
            await self._mark_failed(db, job_id, error)
            raise
