
"""Persist embedded document chunks in PostgreSQL."""

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from dms.core.config import settings
from dms.models.document_chunk import DocumentChunk
from dms.services.embeddings.embedding_service import EmbeddedChunk


class ChunkPersistenceService:
    """Save embedded chunks for a document version."""

    def __init__(self):
        self.embedding_model = settings.EMBEDDING_MODEL
        self.embedding_dimension = settings.EMBEDDING_DIMENSION

    def _build_records(self, document_version_id, embedded_chunks):
        records = []

        for item in embedded_chunks:
            chunk = item.chunk
            embedding = item.embedding

            if len(embedding) != self.embedding_dimension:
                raise ValueError(
                    f"Expected embedding dimension {self.embedding_dimension}, "
                    f"got {len(embedding)}."
                )

            records.append(
                DocumentChunk(
                    document_version_id=document_version_id,
                    chunk_index=chunk.chunk_index,
                    content=chunk.content,
                    content_hash=chunk.content_hash,
                    embedding=embedding,
                    embedding_model=self.embedding_model,
                    start_page=chunk.start_page,
                    end_page=chunk.end_page,
                    start_char=chunk.start_char,
                    end_char=chunk.end_char,
                    token_count=chunk.token_count,
                    section_path=chunk.section_path,
                    metadata_={},
                )
            )

        return records

    async def persist_chunks(
        self,
        db: AsyncSession,
        document_version_id,
        embedded_chunks,
    ):
        """Replace existing chunks for a version atomically."""
        records = self._build_records(
            document_version_id,
            embedded_chunks,
        )

        await db.execute(
            delete(DocumentChunk)
            .where(
                DocumentChunk.document_version_id == document_version_id
            )
            .execution_options(synchronize_session=False)
        )

        if not records:
            await db.flush()
            return []

        db.add_all(records)
        await db.flush()

        return records
