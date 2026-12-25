
"""Test document chunking service."""

import hashlib

import pytest

from dms.services.ingestion.chunking.token_counter import TokenCounter
from dms.services.ingestion.chunking.chunk_assembler import ChunkSegment
from dms.services.ingestion.chunking_service import ChunkingService
from dms.services.ingestion.parsers.base import ParsedDocument, ParsedPage


class FakeChunker:
    """Return deterministic chunks for service tests."""

    def __init__(self, segments):
        self.segments = segments
        self.token_counter = TokenCounter()

    def chunk_with_offsets(self, text):
        return self.segments


@pytest.fixture
def parsed_document():
    return ParsedDocument(
        file_name="employee-policy.pdf",
        file_type="pdf",
        pages=[
            ParsedPage(
                page_number=1,
                text="Employees must submit leave requests.",
                metadata={},
            ),
            ParsedPage(
                page_number=2,
                text="Managers approve those requests.",
                metadata={},
            ),
        ],
        metadata={},
        warnings=[],
    )


def test_combine_pages(parsed_document):
    service = ChunkingService(chunker=FakeChunker([]))

    text, page_ranges = service._combine_pages(parsed_document)

    assert text == (
        "Employees must submit leave requests."
        "\n\n"
        "Managers approve those requests."
    )

    assert page_ranges == [
        (0, 37, 1),
        (39, 71, 2),
    ]


def test_chunk_spanning_multiple_pages(parsed_document):
    text = (
        "Employees must submit leave requests."
        "\n\n"
        "Managers approve those requests."
    )

    fake_chunker = FakeChunker([
        ChunkSegment(text, 0, len(text)),
    ])

    service = ChunkingService(chunker=fake_chunker)

    chunks = service.chunk_document(parsed_document)

    assert len(chunks) == 1

    chunk = chunks[0]

    assert chunk.content == text
    assert chunk.start_page == 1
    assert chunk.end_page == 2
    assert chunk.start_char == 0
    assert chunk.end_char == len(text)


def test_chunk_within_single_page(parsed_document):
    text = (
        "Employees must submit leave requests."
        "\n\n"
        "Managers approve those requests."
    )

    start = 40
    end = len(text)

    fake_chunker = FakeChunker([
        ChunkSegment(text[start:end], start, end),
    ])

    service = ChunkingService(chunker=fake_chunker)

    chunks = service.chunk_document(parsed_document)

    assert len(chunks) == 1
    assert chunks[0].start_page == 2
    assert chunks[0].end_page == 2


def test_chunk_metadata(parsed_document):
    text = (
        "Employees must submit leave requests."
        "\n\n"
        "Managers approve those requests."
    )

    fake_chunker = FakeChunker([
        ChunkSegment(text, 0, len(text)),
    ])

    service = ChunkingService(chunker=fake_chunker)

    chunks = service.chunk_document(parsed_document)
    chunk = chunks[0]

    expected_hash = hashlib.sha256(
        text.encode("utf-8")
    ).hexdigest()

    assert chunk.chunk_index == 0
    assert chunk.content_hash == expected_hash
    assert chunk.token_count > 0
    assert chunk.section_path is None


def test_empty_document():
    document = ParsedDocument(
        file_name="empty.txt",
        file_type="txt",
        pages=[],
        metadata={},
        warnings=[],
    )

    service = ChunkingService(chunker=FakeChunker([]))

    assert service.chunk_document(document) == []


def test_unknown_page_numbers():
    document = ParsedDocument(
        file_name="notes.docx",
        file_type="docx",
        pages=[
            ParsedPage(
                page_number=None,
                text="Some document content.",
                metadata={},
            ),
        ],
        metadata={},
        warnings=[],
    )

    text = "Some document content."

    service = ChunkingService(
        chunker=FakeChunker([
            ChunkSegment(text, 0, len(text)),
        ])
    )

    chunks = service.chunk_document(document)

    assert chunks[0].start_page is None
    assert chunks[0].end_page is None
