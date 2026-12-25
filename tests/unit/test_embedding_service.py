
import math

import pytest

from dms.services.ingestion.chunking_service import ChunkRecord
from dms.services.embeddings.embedding_service import EmbeddingService


class FakeEmbedder:
    def __init__(self, dimension=384):
        self.dimension = dimension
        self.calls = []

    def embed(self, texts):
        self.calls.append(list(texts))
        return [
            [0.1] * self.dimension
            for _ in texts
        ]


def make_chunk(index):
    return ChunkRecord(
        chunk_index=index,
        content=f"Document chunk {index}",
        content_hash=f"hash-{index}",
        start_char=index * 100,
        end_char=(index + 1) * 100,
        start_page=1,
        end_page=1,
        token_count=10,
    )


def test_embed_chunks():
    embedder = FakeEmbedder()
    service = EmbeddingService(embedder=embedder)

    chunks = [make_chunk(0), make_chunk(1)]
    results = service.embed_chunks(chunks)

    assert len(results) == 2
    assert results[0].chunk == chunks[0]
    assert results[1].chunk == chunks[1]
    assert len(results[0].embedding) == 384
    assert len(results[1].embedding) == 384


def test_embedding_batches():
    embedder = FakeEmbedder()
    service = EmbeddingService(embedder=embedder, batch_size=2)

    chunks = [make_chunk(i) for i in range(5)]
    results = service.embed_chunks(chunks)

    assert len(results) == 5
    assert [len(call) for call in embedder.calls] == [2, 2, 1]


def test_embedding_order_is_preserved():
    class OrderedEmbedder:
        def embed(self, texts):
            return [
                [float(int(text[-1]))] * 384
                for text in texts
            ]

    service = EmbeddingService(embedder=OrderedEmbedder())
    chunks = [make_chunk(i) for i in range(3)]

    results = service.embed_chunks(chunks)

    assert [result.embedding[0] for result in results] == [0.0, 1.0, 2.0]


def test_empty_chunks():
    service = EmbeddingService(embedder=FakeEmbedder())

    assert service.embed_chunks([]) == []


def test_invalid_embedding_count():
    class InvalidEmbedder:
        def embed(self, texts):
            return [[0.1] * 384]

    service = EmbeddingService(embedder=InvalidEmbedder())

    with pytest.raises(ValueError, match="Expected 2 embeddings"):
        service.embed_chunks([make_chunk(0), make_chunk(1)])


def test_invalid_embedding_dimension():
    service = EmbeddingService(embedder=FakeEmbedder(dimension=100))

    with pytest.raises(ValueError, match="expected 384"):
        service.embed_chunks([make_chunk(0)])


def test_non_finite_embedding_values():
    class InvalidEmbedder:
        def embed(self, texts):
            vector = [0.1] * 384
            vector[0] = math.nan
            return [vector]

    service = EmbeddingService(embedder=InvalidEmbedder())

    with pytest.raises(ValueError, match="invalid values"):
        service.embed_chunks([make_chunk(0)])


def test_invalid_batch_size():
    with pytest.raises(ValueError, match="batch_size"):
        EmbeddingService(batch_size=0)
