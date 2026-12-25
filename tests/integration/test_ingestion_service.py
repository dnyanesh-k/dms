
"""Integration tests for document ingestion orchestration."""

import uuid
from types import SimpleNamespace

import pytest
from sqlalchemy import select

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
from dms.services.embeddings.embedding_service import EmbeddedChunk
from dms.services.ingestion.chunking_service import ChunkRecord
from dms.services.ingestion.ingestion_service import IngestionService
from dms.services.ingestion.parsers.base import (
    ParsedDocument,
    ParsedPage,
)


class FakeStorage:
    def download_file(self, storage_key):
        return b"test document content"


class FakeParser:
    def parse(self, file_path):
        return ParsedDocument(
            file_name="test.txt",
            file_type="text/plain",
            pages=[
                ParsedPage(
                    page_number=1,
                    text="This is a test document.",
                )
            ],
        )


class FakeParserFactory:
    @classmethod
    def get_parser(cls, file_path):
        return FakeParser()


class FakeChunkingService:
    def chunk_document(self, parsed_document):
        content = parsed_document.full_text

        return [
            ChunkRecord(
                chunk_index=0,
                content=content,
                content_hash="a" * 64,
                start_char=0,
                end_char=len(content),
                start_page=1,
                end_page=1,
                token_count=7,
            )
        ]


class FakeEmbeddingService:
    def embed_chunks(self, chunks):
        return [
            EmbeddedChunk(
                chunk=chunk,
                embedding=[0.1] * 384,
            )
            for chunk in chunks
        ]


class FailingParser:
    def parse(self, file_path):
        raise ValueError("Test parser failure.")


class FailingParserFactory:
    @classmethod
    def get_parser(cls, file_path):
        return FailingParser()


async def create_ingestion_records(db):
    document = Document(
        title="Test document",
        description="Integration test",
        category="test",
    )
    db.add(document)
    await db.flush()

    version = DocumentVersion(
        document_id=document.id,
        version_number=1,
        file_name="test.txt",
        storage_key="documents/test/original.txt",
        mime_type="text/plain",
        file_size_bytes=100,
        file_hash="b" * 64,
        status=DocumentVersionStatus.PROCESSING,
    )
    db.add(version)
    await db.flush()

    job = IngestionJob(
        document_version_id=version.id,
        status=IngestionJobStatus.PENDING,
        attempt_number=1,
    )
    db.add(job)
    await db.commit()

    return document, version, job


@pytest.mark.asyncio
async def test_ingestion_completes_successfully(db_session):
    document, version, job = await create_ingestion_records(db_session)

    service = IngestionService(
        storage=FakeStorage(),
        parser_factory=FakeParserFactory,
        chunking_service=FakeChunkingService(),
        embedding_service=FakeEmbeddingService(),
    )

    result = await service.process_job(db_session, job.id)

    await db_session.refresh(result)
    await db_session.refresh(version)

    assert result.status == IngestionJobStatus.COMPLETED
    assert result.started_at is not None
    assert result.completed_at is not None
    assert result.error_message is None

    assert version.status == DocumentVersionStatus.ACTIVE

    chunks = (
        await db_session.execute(
            select(DocumentChunk).where(
                DocumentChunk.document_version_id == version.id
            )
        )
    ).scalars().all()

    assert len(chunks) == 1
    assert chunks[0].content == "This is a test document."
    assert len(chunks[0].embedding) == 384


@pytest.mark.asyncio
async def test_ingestion_failure_marks_job_and_version_failed(db_session):
    document, version, job = await create_ingestion_records(db_session)

    service = IngestionService(
        storage=FakeStorage(),
        parser_factory=FailingParserFactory,
        chunking_service=FakeChunkingService(),
        embedding_service=FakeEmbeddingService(),
    )

    with pytest.raises(ValueError, match="Test parser failure"):
        await service.process_job(db_session, job.id)

    await db_session.refresh(job)
    await db_session.refresh(version)

    assert job.status == IngestionJobStatus.FAILED
    assert job.error_code == "ValueError"
    assert "Test parser failure" in job.error_message

    assert version.status == DocumentVersionStatus.FAILED

    chunks = (
        await db_session.execute(
            select(DocumentChunk).where(
                DocumentChunk.document_version_id == version.id
            )
        )
    ).scalars().all()

    assert chunks == []


@pytest.mark.asyncio
async def test_ingestion_rejects_non_pending_job(db_session):
    document, version, job = await create_ingestion_records(db_session)

    job.status = IngestionJobStatus.COMPLETED
    await db_session.commit()

    service = IngestionService(storage=FakeStorage())

    with pytest.raises(ValueError, match="Cannot process"):
        await service.process_job(db_session, job.id)

    await db_session.refresh(job)
    assert job.status == IngestionJobStatus.COMPLETED


@pytest.mark.asyncio
async def test_prevents_two_jobs_processing_same_version(db_session):
    document, version, first_job = await create_ingestion_records(
        db_session
    )

    second_job = IngestionJob(
        document_version_id=version.id,
        status=IngestionJobStatus.PENDING,
        attempt_number=2,
    )
    db_session.add(second_job)
    await db_session.commit()

    service = IngestionService(storage=FakeStorage())

    # First job successfully claims the version.
    await service._start_job(db_session, first_job.id)

    # Another job cannot claim the same version.
    with pytest.raises(ValueError, match="already being processed"):
        await service._start_job(db_session, second_job.id)

    await db_session.refresh(first_job)
    await db_session.refresh(second_job)

    assert first_job.status == IngestionJobStatus.PROCESSING
    assert second_job.status == IngestionJobStatus.PENDING

