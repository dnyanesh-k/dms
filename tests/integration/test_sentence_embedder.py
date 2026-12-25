
"""Test sentence embedding generation."""

import numpy as np

from dms.services.ingestion.chunking.sentence_embedder import SentenceEmbedder


class FakeEmbeddingModel:
    tokenizer = None

    def encode(self, sentences, **kwargs):
        return np.array([
            [1.0, 0.0],
            [0.0, 1.0],
        ], dtype=np.float32)


def test_sentence_embeddings():
    embedder = SentenceEmbedder(model=FakeEmbeddingModel())

    embeddings = embedder.embed(["Leave policy", "Payroll policy"])

    assert embeddings.shape == (2, 2)
    assert embeddings.dtype == np.float32


def test_empty_sentence_list():
    embedder = SentenceEmbedder(model=FakeEmbeddingModel())

    embeddings = embedder.embed([])

    assert embeddings.shape == (0, 0)
