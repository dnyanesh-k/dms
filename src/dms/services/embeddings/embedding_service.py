
"""Generate and validate embeddings for document chunks."""

import math
from dataclasses import dataclass
from typing import Sequence

from dms.core.config import settings
from dms.services.ingestion.chunking.sentence_embedder import SentenceEmbedder
from dms.services.ingestion.chunking_service import ChunkRecord


@dataclass(frozen=True)
class EmbeddedChunk:
    """A document chunk paired with its embedding."""

    chunk: ChunkRecord
    embedding: list[float]


class EmbeddingService:
    """Generate chunk embeddings in batches."""

    def __init__(self, embedder=None, batch_size: int = 32):
        if batch_size <= 0:
            raise ValueError("batch_size must be positive.")

        self.embedder = embedder
        self.batch_size = batch_size
        self.dimension = settings.EMBEDDING_DIMENSION

    def _get_embedder(self):
        if self.embedder is None:
            self.embedder = SentenceEmbedder()
        return self.embedder

    def _validate_embeddings(self, embeddings, expected_count: int):
        if hasattr(embeddings, "tolist"):
            embeddings = embeddings.tolist()

        if len(embeddings) != expected_count:
            raise ValueError(
                f"Expected {expected_count} embeddings, got {len(embeddings)}."
            )

        validated = []

        for index, vector in enumerate(embeddings):
            values = [float(value) for value in vector]

            if len(values) != self.dimension:
                raise ValueError(
                    f"Embedding {index} has dimension {len(values)}; "
                    f"expected {self.dimension}."
                )

            if not all(math.isfinite(value) for value in values):
                raise ValueError(f"Embedding {index} contains invalid values.")

            validated.append(values)

        return validated

    def embed_chunks(
        self,
        chunks: Sequence[ChunkRecord],
    ) -> list[EmbeddedChunk]:
        if not chunks:
            return []

        embedder = self._get_embedder()
        results = []

        for start in range(0, len(chunks), self.batch_size):
            batch = chunks[start:start + self.batch_size]
            texts = [chunk.content for chunk in batch]

            embeddings = embedder.embed(texts)
            embeddings = self._validate_embeddings(
                embeddings,
                expected_count=len(batch),
            )

            results.extend(
                EmbeddedChunk(chunk=chunk, embedding=embedding)
                for chunk, embedding in zip(batch, embeddings)
            )

        return results
