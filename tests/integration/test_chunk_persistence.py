
import uuid

import pytest
import pytest_asyncio
from sqlalchemy import select

from dms.models.document import Document
from dms.models.document_version import DocumentVersion
from dms.models.document_chunk import DocumentChunk
from dms.services.ingestion.chunking_service import ChunkRecord
from dms.services.embeddings.embedding_service import EmbeddedChunk
from dms.services.ingestion.chunk_persistence_service import (
    ChunkPersistenceService,
)


def make_embedded_chunk(index=0):
    chunk = ChunkRecord(
        chunk_index=index,
        content=f"Integration test chunk {index}",
        content_hash=f"hash-{index}",
        start_char=index * 100,
        end_char=(index + 1) * 100,
        start_page=1,
        end_page=2,
        token_count=20,
        section_path="Introduction",
    )

    return EmbeddedChunk(
        chunk=chunk,
        embedding=[0.1] * 384,
    )


@pytest_asyncio.fixture
async def document_version(db_session):
    document = Document(
        title="Integration Test Document",
        description="Document for chunk persistence testing",
        category="testing",
    )
    db_session.add(document)
    await db_session.flush()

    version = DocumentVersion(
        document_id=document.id,
        version_number=1,
        file_name="integration-test.pdf",
        storage_key=f"test/{uuid.uuid4()}/original.pdf",
        mime_type="application/pdf",
        file_size_bytes=1024,
        file_hash="a" * 64,
    )
    db_session.add(version)
    await db_session.flush()

    return version


@pytest.mark.asyncio
async def test_persist_and_retrieve_chunks(
    db_session,
    document_version,
):
    service = ChunkPersistenceService()
    embedded_chunks = [
        make_embedded_chunk(0),
        make_embedded_chunk(1),
    ]

    records = await service.persist_chunks(
        db_session,
        document_version.id,
        embedded_chunks,
    )

    await db_session.commit()

    result = await db_session.execute(
        select(DocumentChunk)
        .where(
            DocumentChunk.document_version_id == document_version.id
        )
        .order_by(DocumentChunk.chunk_index)
    )
    saved_chunks = result.scalars().all()

    assert len(records) == 2
    assert len(saved_chunks) == 2

    first = saved_chunks[0]

    assert first.chunk_index == 0
    assert first.content == "Integration test chunk 0"
    assert first.content_hash == "hash-0"
    assert first.embedding_model == service.embedding_model
    assert len(first.embedding) == 384
    assert first.start_page == 1
    assert first.end_page == 2
    assert first.start_char == 0
    assert first.end_char == 100
    assert first.token_count == 20
    assert first.section_path == "Introduction"
    assert first.metadata_ == {}

    assert saved_chunks[1].chunk_index == 1


@pytest.mark.asyncio
async def test_persist_chunks_with_unknown_pages(
    db_session,
    document_version,
):
    chunk = ChunkRecord(
        chunk_index=0,
        content="Plain text document",
        content_hash="plain-hash",
        start_char=0,
        end_char=20,
        start_page=None,
        end_page=None,
        token_count=5,
    )

    embedded = EmbeddedChunk(
        chunk=chunk,
        embedding=[0.2] * 384,
    )

    service = ChunkPersistenceService()

    await service.persist_chunks(
        db_session,
        document_version.id,
        [embedded],
    )
    await db_session.commit()

    result = await db_session.execute(
        select(DocumentChunk).where(
            DocumentChunk.document_version_id == document_version.id
        )
    )
    saved = result.scalar_one()

    assert saved.start_page is None
    assert saved.end_page is None


@pytest.mark.asyncio
async def test_persist_chunks_replaces_existing_chunks(db_session):
    from sqlalchemy import select
    from dms.models.document_chunk import DocumentChunk

    document = Document(
        title="Idempotency Test",
        description="Testing chunk replacement",
        category="test",
    )
    db_session.add(document)
    await db_session.flush()

    version = DocumentVersion(
        document_id=document.id,
        version_number=1,
        file_name="test.txt",
        storage_key="documents/test/original.txt",
        mime_type="text/plain",
        file_size_bytes=100,
        file_hash="a" * 64,
    )
    db_session.add(version)
    await db_session.flush()

    service = ChunkPersistenceService()

    original = ChunkRecord(
        chunk_index=0,
        content="Original content",
        content_hash="b" * 64,
        start_char=0,
        end_char=16,
        start_page=1,
        end_page=1,
        token_count=3,
    )

    updated = ChunkRecord(
        chunk_index=0,
        content="Updated content",
        content_hash="c" * 64,
        start_char=0,
        end_char=15,
        start_page=1,
        end_page=1,
        token_count=3,
    )

    first = EmbeddedChunk(original, [0.1] * 384)
    second = EmbeddedChunk(updated, [0.2] * 384)

    await service.persist_chunks(db_session, version.id, [first])
    await service.persist_chunks(db_session, version.id, [second])
    await db_session.commit()

    result = await db_session.execute(
        select(DocumentChunk).where(
            DocumentChunk.document_version_id == version.id
        )
    )
    chunks = result.scalars().all()

    assert len(chunks) == 1
    assert chunks[0].content == "Updated content"
