
"""Create structured chunks from parsed documents."""

import hashlib
from dataclasses import dataclass

from dms.services.ingestion.chunking.semantic_chunker import SemanticChunker
from dms.services.ingestion.parsers.base import ParsedDocument


@dataclass(frozen=True)
class ChunkRecord:
    """A document chunk with source metadata."""

    chunk_index: int
    content: str
    content_hash: str
    start_char: int
    end_char: int
    start_page: int | None
    end_page: int | None
    token_count: int
    section_path: str | None = None


class ChunkingService:
    """Convert parsed documents into structured semantic chunks."""

    def __init__(self, chunker=None):
        self.chunker = chunker or SemanticChunker()

    def _combine_pages(self, parsed_document):
        """Combine page text and retain each page's source range."""
        parts = []
        page_ranges = []
        current_offset = 0

        for page in parsed_document.pages:
            if parts:
                separator = "\n\n"
                parts.append(separator)
                current_offset += len(separator)

            page_text = page.text or ""
            start_char = current_offset
            end_char = start_char + len(page_text)

            parts.append(page_text)

            if page_text:
                page_ranges.append(
                    (start_char, end_char, page.page_number)
                )

            current_offset = end_char

        return "".join(parts), page_ranges

    @staticmethod
    def _get_page_range(start_char, end_char, page_ranges):
        """Find the first and last source pages touched by a chunk."""
        overlapping_pages = [
            page_number
            for page_start, page_end, page_number in page_ranges
            if page_start < end_char and page_end > start_char
        ]

        if not overlapping_pages:
            return None, None

        # Unknown page boundaries must not produce misleading citations.
        if any(page is None for page in overlapping_pages):
            return None, None

        return overlapping_pages[0], overlapping_pages[-1]

    def chunk_document(
        self,
        parsed_document: ParsedDocument,
    ) -> list[ChunkRecord]:
        """Generate chunks and preserve their source metadata."""
        text, page_ranges = self._combine_pages(parsed_document)

        if not text.strip():
            return []

        segments = self.chunker.chunk_with_offsets(text)

        records = []

        for index, segment in enumerate(segments):
            content = segment.content

            if not content.strip():
                continue

            start_page, end_page = self._get_page_range(
                segment.start_char,
                segment.end_char,
                page_ranges,
            )

            content_hash = hashlib.sha256(
                content.encode("utf-8")
            ).hexdigest()

            records.append(
                ChunkRecord(
                    chunk_index=len(records),
                    content=content,
                    content_hash=content_hash,
                    start_char=segment.start_char,
                    end_char=segment.end_char,
                    start_page=start_page,
                    end_page=end_page,
                    token_count=self.chunker.token_counter.count(content),
                    section_path=None,
                )
            )

        return records
