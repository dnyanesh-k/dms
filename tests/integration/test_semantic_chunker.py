
"""Test the complete semantic chunking pipeline."""

import numpy as np

from dms.services.ingestion.chunking.semantic_chunker import SemanticChunker


class FakeEmbedder:
    def embed(self, sentences):
        return np.array([
            [1.0, 0.0] if "leave" in sentence.lower()
            else [0.0, 1.0]
            for sentence in sentences
        ], dtype=np.float32)

def test_sentence_segmentation():
    chunker = SemanticChunker(embedder=FakeEmbedder())

    text = (
        "Employees must submit leave requests. "
        "Managers approve those requests. "
        "Payroll is processed monthly."
    )

    sentences = chunker.split_sentences(text)

    assert len(sentences) == 3

    assert sentences[0] == (
        "Employees must submit leave requests.",
        0,
        37,
    )

    assert sentences[1][0] == "Managers approve those requests."
    assert sentences[2][0] == "Payroll is processed monthly."

    for sentence, start, end in sentences:
        assert text[start:end] == sentence

        
def test_empty_text():
    chunker = SemanticChunker(embedder=FakeEmbedder())

    assert chunker.split_sentences("") == []
    assert chunker.chunk("") == []


def test_semantic_chunking():
    chunker = SemanticChunker(
        embedder=FakeEmbedder(),
        target_tokens=100,
        max_tokens=150,
        min_tokens=5,
        overlap_tokens=10,
    )

    text = (
        "Employees submit leave requests. "
        "Managers approve leave requests. "
        "Payroll calculates monthly salaries. "
        "Finance processes salary payments."
    )

    chunks = chunker.chunk(text)

    assert len(chunks) >= 2
    assert all(chunk.strip() for chunk in chunks)


def test_chunking_respects_maximum():
    chunker = SemanticChunker(
        embedder=FakeEmbedder(),
        target_tokens=20,
        max_tokens=30,
        min_tokens=5,
        overlap_tokens=5,
    )

    text = " ".join(["Document processing is important."] * 30)

    chunks = chunker.chunk(text)

    assert all(
        chunker.token_counter.count(chunk) <= 30
        for chunk in chunks
    )
