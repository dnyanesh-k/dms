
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

    def embed(self, sentences: list[str]) -> np.ndarray:
        """Generate one normalized embedding per sentence."""
        if not sentences:
            return np.empty((0, 0), dtype=np.float32)

        embeddings = self.model.encode(
            sentences,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )

        return np.asarray(embeddings, dtype=np.float32)
