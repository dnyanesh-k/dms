
from unittest.mock import AsyncMock, MagicMock

import pytest
import uuid
from sqlalchemy.ext.asyncio import AsyncSession

from dms.services.ingestion.chunking_service import ChunkRecord
from dms.services.embeddings.embedding_service import EmbeddedChunk
from dms.services.ingestion.chunk_persistence_service import (
    ChunkPersistenceService,
)


def make_embedded_chunk(index=0):
    chunk = ChunkRecord(
        chunk_index=index,
        content=f"Document chunk {index}",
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


@pytest.fixture
def db():
    session = MagicMock(spec=AsyncSession)
    session.flush = AsyncMock()
    return session


@pytest.fixture
def service():
    return ChunkPersistenceService()


async def test_persist_chunks(db, service):
    version_id = "00000000-0000-0000-0000-000000000001"
    chunks = [make_embedded_chunk(0), make_embedded_chunk(1)]

    records = await service.persist_chunks(db, version_id, chunks)

    assert len(records) == 2
    assert records[0].chunk_index == 0
    assert records[1].chunk_index == 1
    assert records[0].content == "Document chunk 0"
    assert records[0].start_page == 1
    assert records[0].end_page == 2
    assert records[0].start_char == 0
    assert records[0].end_char == 100
    assert records[0].token_count == 20
    assert records[0].section_path == "Introduction"
    assert len(records[0].embedding) == 384

    db.add_all.assert_called_once_with(records)
    db.flush.assert_awaited_once()


async def test_empty_chunks(db, service):
    records = await service.persist_chunks(
        db,
        "00000000-0000-0000-0000-000000000001",
        [],
    )

    assert records == []
    db.add_all.assert_not_called()
    db.flush.assert_not_awaited()


async def test_invalid_embedding_dimension(db, service):
    item = make_embedded_chunk()
    invalid_item = EmbeddedChunk(
        chunk=item.chunk,
        embedding=[0.1] * 100,
    )

    with pytest.raises(ValueError, match="Expected embedding dimension"):
        await service.persist_chunks(
            db,
            "00000000-0000-0000-0000-000000000001",
            [invalid_item],
        )

    db.add_all.assert_not_called()
    db.flush.assert_not_awaited()


async def test_persistence_does_not_commit(db, service):
    await service.persist_chunks(
        db,
        "00000000-0000-0000-0000-000000000001",
        [make_embedded_chunk()],
    )

    db.commit.assert_not_called()


async def test_page_numbers_can_be_null(db, service):
    item = make_embedded_chunk()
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
        embedding=item.embedding,
    )

    records = await service.persist_chunks(
        db,
        "00000000-0000-0000-0000-000000000001",
        [embedded],
    )

    assert records[0].start_page is None
    assert records[0].end_page is None

@pytest.mark.asyncio
async def test_empty_chunks(db_session):
    service = ChunkPersistenceService()

    result = await service.persist_chunks(
        db_session,
        uuid.uuid4(),
        [],
    )

    assert result == []