"""Assemble semantic chunks while preserving source offsets."""

import re
from dataclasses import dataclass

from dms.services.ingestion.chunking.token_counter import TokenCounter


@dataclass(frozen=True)
class ChunkSegment:
    """A chunk mapped to its original document text."""

    content: str
    start_char: int
    end_char: int


@dataclass(frozen=True)
class _TextUnit:
    """A source-text unit used during chunk assembly."""

    start_char: int
    end_char: int


class ChunkAssembler:
    """Build token-limited chunks with semantic boundaries and overlap."""

    def __init__(
        self,
        token_counter: TokenCounter,
        target_tokens: int = 180,
        max_tokens: int = 220,
        min_tokens: int = 40,
        overlap_tokens: int = 30,
    ):
        if not 0 < min_tokens <= target_tokens <= max_tokens:
            raise ValueError("Expected min <= target <= max.")

        if not 0 <= overlap_tokens < max_tokens:
            raise ValueError("Overlap must be smaller than max_tokens.")

        self.token_counter = token_counter
        self.target_tokens = target_tokens
        self.max_tokens = max_tokens
        self.min_tokens = min_tokens
        self.overlap_tokens = overlap_tokens

    def _split_long_sentence(
        self,
        text: str,
        start_char: int,
        end_char: int,
    ) -> list[_TextUnit]:
        """Split an oversized sentence at word boundaries."""
        sentence = text[start_char:end_char]

        if self.token_counter.count(sentence) <= self.max_tokens:
            return [_TextUnit(start_char, end_char)]

        words = list(re.finditer(r"\S+", sentence))

        if not words:
            return []

        units = []
        unit_start = words[0].start()
        unit_end = words[0].end()

        for word in words:
            candidate_end = word.end()
            candidate = sentence[unit_start:candidate_end]

            if self.token_counter.count(candidate) <= self.max_tokens:
                unit_end = candidate_end
                continue

            if unit_start < unit_end:
                units.append(
                    _TextUnit(
                        start_char + unit_start,
                        start_char + unit_end,
                    )
                )

            unit_start = word.start()
            unit_end = word.end()

            if self.token_counter.count(sentence[unit_start:unit_end]) > self.max_tokens:
                raise ValueError(
                    "A single word exceeds the maximum token limit."
                )

        units.append(
            _TextUnit(
                start_char + unit_start,
                start_char + unit_end,
            )
        )

        return units

    def _build_units(
        self,
        text: str,
        sentence_spans: list[tuple[int, int]],
        boundaries: set[int],
    ) -> tuple[list[_TextUnit], set[int]]:
        """Expand sentence spans into token-limited source units."""
        units = []
        unit_boundaries = set()

        for index, (start, end) in enumerate(sentence_spans):
            if index in boundaries:
                unit_boundaries.add(len(units))

            units.extend(
                self._split_long_sentence(text, start, end)
            )

        return units, unit_boundaries

    def _token_count(
        self,
        text: str,
        start_char: int,
        end_char: int,
    ) -> int:
        """Count tokens in a source-text range."""
        return self.token_counter.count(text[start_char:end_char])

    def _build_chunks(
        self,
        text: str,
        units: list[_TextUnit],
        boundaries: set[int],
    ) -> list[ChunkSegment]:
        """Build core chunks before merging and overlap."""
        chunks = []
        current_start = None
        current_end = None

        for index, unit in enumerate(units):
            if current_start is None:
                current_start = unit.start_char
                current_end = unit.end_char
                continue

            candidate_tokens = self._token_count(
                text,
                current_start,
                unit.end_char,
            )
            current_tokens = self._token_count(
                text,
                current_start,
                current_end,
            )

            semantic_split = (
                index in boundaries
                and current_tokens >= self.min_tokens
            )

            target_split = (
                current_tokens >= self.min_tokens
                and candidate_tokens > self.target_tokens
            )

            maximum_split = candidate_tokens > self.max_tokens

            if semantic_split or target_split or maximum_split:
                chunks.append(
                    ChunkSegment(
                        text[current_start:current_end],
                        current_start,
                        current_end,
                    )
                )
                current_start = unit.start_char

            current_end = unit.end_char

        if current_start is not None:
            chunks.append(
                ChunkSegment(
                    text[current_start:current_end],
                    current_start,
                    current_end,
                )
            )

        return chunks

    def _merge_short_chunks(
        self,
        text: str,
        chunks: list[ChunkSegment],
    ) -> list[ChunkSegment]:
        """Merge undersized chunks when the maximum allows it."""
        chunks = chunks.copy()
        index = 0

        while index < len(chunks):
            current = chunks[index]

            if self._token_count(
                text,
                current.start_char,
                current.end_char,
            ) >= self.min_tokens:
                index += 1
                continue

            candidates = []

            if index > 0:
                previous = chunks[index - 1]
                if self._token_count(
                    text,
                    previous.start_char,
                    current.end_char,
                ) <= self.max_tokens:
                    candidates.append(
                        (
                            index - 1,
                            ChunkSegment(
                                text[previous.start_char:current.end_char],
                                previous.start_char,
                                current.end_char,
                            ),
                        )
                    )

            if index + 1 < len(chunks):
                following = chunks[index + 1]
                if self._token_count(
                    text,
                    current.start_char,
                    following.end_char,
                ) <= self.max_tokens:
                    candidates.append(
                        (
                            index,
                            ChunkSegment(
                                text[current.start_char:following.end_char],
                                current.start_char,
                                following.end_char,
                            ),
                        )
                    )

            if not candidates:
                index += 1
                continue

            merge_index, merged = candidates[0]
            chunks[merge_index:merge_index + 2] = [merged]
            index = max(0, merge_index - 1)

        return chunks

    def _apply_overlap(
        self,
        text: str,
        chunks: list[ChunkSegment],
    ) -> list[ChunkSegment]:
        """Extend chunks with source text from the previous chunk."""
        if self.overlap_tokens == 0 or len(chunks) < 2:
            return chunks

        result = [chunks[0]]

        for chunk in chunks[1:]:
            previous = result[-1]
            previous_text = text[
                previous.start_char:previous.end_char
            ]

            word_matches = list(re.finditer(r"\S+", previous_text))
            overlap_start = None

            for match in reversed(word_matches):
                candidate_start = previous.start_char + match.start()
                candidate = text[candidate_start:previous.end_char]

                if self.token_counter.count(candidate) > self.overlap_tokens:
                    break

                overlap_start = candidate_start

            if overlap_start is None:
                result.append(chunk)
                continue

            start_char = min(overlap_start, chunk.start_char)
            candidate_text = text[start_char:chunk.end_char]

            if self.token_counter.count(candidate_text) > self.max_tokens:
                result.append(chunk)
                continue

            result.append(
                ChunkSegment(
                    candidate_text,
                    start_char,
                    chunk.end_char,
                )
            )

        return result

    def assemble(
        self,
        text: str,
        sentence_spans: list[tuple[int, int]],
        boundaries: list[int],
    ) -> list[ChunkSegment]:
        """Generate chunks with original source offsets."""
        if not text or not sentence_spans:
            return []

        if any(
            start < 0 or end > len(text) or start >= end
            for start, end in sentence_spans
        ):
            raise ValueError("Invalid sentence span.")

        if any(
            index < 0 or index >= len(sentence_spans)
            for index in boundaries
        ):
            raise ValueError("Boundary index is outside the sentence range.")

        units, unit_boundaries = self._build_units(
            text,
            sentence_spans,
            set(boundaries),
        )

        chunks = self._build_chunks(text, units, unit_boundaries)
        chunks = self._merge_short_chunks(text, chunks)

        return self._apply_overlap(text, chunks)