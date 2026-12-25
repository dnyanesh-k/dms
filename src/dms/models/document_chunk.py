
import uuid
from datetime import datetime
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from dms.models.base import Base


class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=func.gen_random_uuid(),
    )

    document_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("document_versions.id", ondelete="CASCADE"),
        nullable=False,
    )

    chunk_index: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    content_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    embedding: Mapped[list[float]] = mapped_column(
        Vector(384),
        nullable=False,
    )

    embedding_model: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    start_page: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    end_page: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    start_char: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    end_char: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    token_count: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    section_path: Mapped[str | None] = mapped_column(
        String(1000),
        nullable=True,
    )

    metadata_: Mapped[dict[str, Any]] = mapped_column(
        "metadata",
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        UniqueConstraint(
            "document_version_id",
            "chunk_index",
            name="uq_document_chunk_version_index",
        ),
        CheckConstraint(
            "chunk_index >= 0",
            name="ck_document_chunk_index_nonnegative",
        ),
        CheckConstraint(
            "length(trim(content)) > 0",
            name="ck_document_chunk_content_not_empty",
        ),
        CheckConstraint(
            "start_page IS NULL OR start_page > 0",
            name="ck_document_chunk_start_page_positive",
        ),
        CheckConstraint(
            "end_page IS NULL OR end_page > 0",
            name="ck_document_chunk_end_page_positive",
        ),
        CheckConstraint(
            "(start_page IS NULL AND end_page IS NULL) OR "
            "(start_page IS NOT NULL AND end_page IS NOT NULL "
            "AND end_page >= start_page)",
            name="ck_document_chunk_valid_page_range",
        ),
        CheckConstraint(
            "start_char IS NULL OR start_char >= 0",
            name="ck_document_chunk_start_nonnegative",
        ),
        CheckConstraint(
            "end_char IS NULL OR end_char >= 0",
            name="ck_document_chunk_end_nonnegative",
        ),
        CheckConstraint(
            "start_char IS NULL OR end_char IS NULL "
            "OR end_char >= start_char",
            name="ck_document_chunk_valid_offsets",
        ),
        CheckConstraint(
            "token_count IS NULL OR token_count >= 0",
            name="ck_document_chunk_token_count_nonnegative",
        ),
        Index(
            "ix_document_chunks_version",
            "document_version_id",
        ),
        Index(
            "ix_document_chunks_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={
                "m": 16,
                "ef_construction": 64,
            },
            postgresql_ops={
                "embedding": "vector_cosine_ops",
            },
        ),
    )
