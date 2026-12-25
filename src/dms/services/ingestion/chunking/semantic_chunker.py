"""Split documents into semantic chunks with source offsets."""

import nltk
from nltk.tokenize.punkt import PunktTokenizer

from dms.services.ingestion.chunking.sentence_embedder import SentenceEmbedder
from dms.services.ingestion.chunking.similarity import adjacent_similarities
from dms.services.ingestion.chunking.boundary_detector import BoundaryDetector
from dms.services.ingestion.chunking.chunk_assembler import (
    ChunkAssembler,
    ChunkSegment,
)
from dms.services.ingestion.chunking.token_counter import TokenCounter


class SemanticChunker:
    """Split documents using semantic boundaries and token limits."""

    def __init__(
        self,
        language: str = "english",
        target_tokens: int = 180,
        max_tokens: int = 220,
        min_tokens: int = 40,
        overlap_tokens: int = 30,
        similarity_threshold: float = 0.55,
        embedder=None,
        token_counter=None,
    ):
        self.language = language
        self._ensure_tokenizer()
        self.sentence_tokenizer = PunktTokenizer(language)

        self.embedder = embedder
        self._custom_token_counter = token_counter is not None
        self.token_counter = token_counter or TokenCounter()

        self.boundary_detector = BoundaryDetector(similarity_threshold)

        self.chunk_settings = {
            "target_tokens": target_tokens,
            "max_tokens": max_tokens,
            "min_tokens": min_tokens,
            "overlap_tokens": overlap_tokens,
        }

        self.assembler = ChunkAssembler(
            token_counter=self.token_counter,
            **self.chunk_settings,
        )

    def _ensure_tokenizer(self):
        """Download NLTK sentence data when missing."""
        try:
            nltk.data.find("tokenizers/punkt_tab")
        except LookupError:
            if not nltk.download("punkt_tab", quiet=True):
                raise LookupError("Unable to download NLTK punkt_tab.")

    def split_sentences(self, text: str) -> list[tuple[str, int, int]]:
        """Return sentences with their original character offsets."""
        if not text or not text.strip():
            return []

        results = []

        for start, end in self.sentence_tokenizer.span_tokenize(text):
            while start < end and text[start].isspace():
                start += 1

            while end > start and text[end - 1].isspace():
                end -= 1

            if start < end:
                results.append((text[start:end], start, end))

        return results

    def _prepare_embedder(self):
        """Load the model and configure its tokenizer."""
        if self.embedder is None:
            self.embedder = SentenceEmbedder()

        if not self._custom_token_counter:
            tokenizer = getattr(self.embedder, "tokenizer", None)

            if tokenizer is not None:
                self.token_counter = TokenCounter(tokenizer=tokenizer)
                self.assembler = ChunkAssembler(
                    token_counter=self.token_counter,
                    **self.chunk_settings,
                )

    def chunk_with_offsets(self, text: str) -> list[ChunkSegment]:
        """Generate semantic chunks with original source offsets."""
        sentence_data = self.split_sentences(text)

        if not sentence_data:
            return []

        sentences = [item[0] for item in sentence_data]
        sentence_spans = [
            (item[1], item[2])
            for item in sentence_data
        ]

        self._prepare_embedder()

        embeddings = self.embedder.embed(sentences)
        similarities = adjacent_similarities(embeddings)
        boundaries = self.boundary_detector.detect(similarities)

        return self.assembler.assemble(
            text=text,
            sentence_spans=sentence_spans,
            boundaries=boundaries,
        )

    def chunk(self, text: str) -> list[str]:
        """Generate semantic chunks as plain text."""
        return [
            chunk.content
            for chunk in self.chunk_with_offsets(text)
        ]