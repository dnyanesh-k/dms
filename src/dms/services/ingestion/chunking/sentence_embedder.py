
"""Generate sentence embeddings."""

import numpy as np
from sentence_transformers import SentenceTransformer

from dms.core.config import settings


class SentenceEmbedder:
    """Convert sentences into normalized vectors."""

    def __init__(self, model=None):
        self.model = model if model is not None else SentenceTransformer(
            settings.EMBEDDING_MODEL
        )

    @property
    def tokenizer(self):
        """Expose the model tokenizer for accurate token counting."""
        return getattr(self.model, "tokenizer", None)

    def _split_overlength_text(self, text: str):
        """Split oversized text into model-safe token windows."""
        tokenizer = self.tokenizer

        if tokenizer is None:
            raise RuntimeError("Model tokenizer is unavailable.")

        max_length = self.model.max_seq_length
        special_tokens = tokenizer.num_special_tokens_to_add(pair=False)
        payload_limit = max_length - special_tokens

        if payload_limit <= 0:
            raise ValueError("Invalid model token limit.")

        token_ids = tokenizer.encode(
            text,
            add_special_tokens=False,
        ).ids

        if len(token_ids) <= payload_limit:
            return [(text, len(token_ids))]

        windows = []

        for start in range(0, len(token_ids), payload_limit):
            token_window = token_ids[start:start + payload_limit]

            segment = tokenizer.decode(
                token_window,
                skip_special_tokens=True,
                clean_up_tokenization_spaces=False,
            )

            if segment.strip():
                windows.append((segment, len(token_window)))

        return windows

    def embed(self, sentences: list[str]) -> np.ndarray:
        """Generate one normalized embedding per input sentence."""
        if not sentences:
            dimension = self.model.get_sentence_embedding_dimension()
            return np.empty((0, dimension), dtype=np.float32)

        segments = []
        sentence_mapping = []

        for sentence in sentences:
            windows = self._split_overlength_text(sentence)
            indices = []

            for segment, token_count in windows:
                indices.append((len(segments), token_count))
                segments.append(segment)

            sentence_mapping.append(indices)

        vectors = self.model.encode(
            segments,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )

        results = []

        for indices in sentence_mapping:
            selected = np.asarray(
                [vectors[index] for index, _ in indices],
                dtype=np.float32,
            )

            weights = np.asarray(
                [count for _, count in indices],
                dtype=np.float32,
            )

            embedding = np.average(
                selected,
                axis=0,
                weights=weights,
            )

            norm = np.linalg.norm(embedding)

            if norm > 0:
                embedding = embedding / norm

            results.append(embedding)

        return np.asarray(results, dtype=np.float32)
