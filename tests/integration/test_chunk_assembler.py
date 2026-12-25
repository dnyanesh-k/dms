"""Test semantic chunk assembly and source offset preservation."""

import pytest

from dms.services.ingestion.chunking.chunk_assembler import ChunkAssembler
from dms.services.ingestion.chunking.token_counter import TokenCounter


@pytest.fixture
def counter():
    return TokenCounter()


@pytest.fixture
def assembler(counter):
    return ChunkAssembler(
        token_counter=counter,
        target_tokens=30,
        max_tokens=40,
        min_tokens=10,
        overlap_tokens=5,
    )


def make_source(sentences):
    """Build source text and sentence character spans."""
    text = ""
    spans = []

    for sentence in sentences:
        if text:
            text += " "

        start = len(text)
        text += sentence
        spans.append((start, len(text)))

    return text, spans


def test_empty_input(assembler):
    assert assembler.assemble("", [], []) == []


def test_semantic_boundary(counter):
    assembler = ChunkAssembler(
        counter,
        target_tokens=100,
        max_tokens=150,
        min_tokens=5,
        overlap_tokens=0,
    )

    sentences = [
        "Employees submit leave requests.",
        "Managers approve leave requests.",
        "Payroll calculates monthly salaries.",
        "Finance processes salary payments.",
    ]

    text, spans = make_source(sentences)
    chunks = assembler.assemble(text, spans, [2])

    assert len(chunks) == 2
    assert "leave requests" in chunks[0].content
    assert "monthly salaries" in chunks[1].content


def test_maximum_token_limit(assembler, counter):
    sentences = [
        "This is a test sentence. " * 5
        for _ in range(8)
    ]

    text, spans = make_source(sentences)
    chunks = assembler.assemble(text, spans, [])

    assert len(chunks) > 1
    assert all(
        counter.count(chunk.content) <= 40
        for chunk in chunks
    )


def test_oversized_sentence(assembler, counter):
    sentence = " ".join(["important"] * 100)

    text, spans = make_source([sentence])
    chunks = assembler.assemble(text, spans, [])

    assert len(chunks) > 1
    assert all(
        counter.count(chunk.content) <= 40
        for chunk in chunks
    )


def test_overlap_preserves_source_offsets(counter):
    assembler = ChunkAssembler(
        counter,
        target_tokens=10,
        max_tokens=20,
        min_tokens=2,
        overlap_tokens=3,
    )

    sentences = [
        "alpha beta gamma delta epsilon",
        "zeta eta theta iota kappa",
    ]

    text, spans = make_source(sentences)
    chunks = assembler.assemble(text, spans, [1])

    assert len(chunks) == 2

    first, second = chunks

    assert second.start_char < spans[1][0]
    assert second.end_char == spans[1][1]

    assert first.content == text[first.start_char:first.end_char]
    assert second.content == text[second.start_char:second.end_char]

    overlap_text = text[second.start_char:spans[1][0]].strip()

    assert overlap_text
    assert overlap_text in second.content

    assert all(
        counter.count(chunk.content) <= 20
        for chunk in chunks
    )


def test_short_chunks_merge_when_possible(counter):
    assembler = ChunkAssembler(
        counter,
        target_tokens=20,
        max_tokens=50,
        min_tokens=10,
        overlap_tokens=0,
    )

    sentences = [
        " ".join(["document"] * 20),
        "Short ending.",
    ]

    text, spans = make_source(sentences)
    chunks = assembler.assemble(text, spans, [])

    assert len(chunks) == 1


def test_invalid_configuration(counter):
    with pytest.raises(ValueError):
        ChunkAssembler(
            counter,
            target_tokens=50,
            max_tokens=40,
            min_tokens=10,
        )


def test_invalid_boundary(assembler):
    text, spans = make_source(["A sentence."])

    with pytest.raises(ValueError, match="Boundary index"):
        assembler.assemble(text, spans, [2])


def test_invalid_sentence_span(assembler):
    with pytest.raises(ValueError, match="Invalid sentence span"):
        assembler.assemble(
            "A sentence.",
            [(0, 100)],
            [],
        )