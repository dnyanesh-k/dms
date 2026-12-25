
"""Calculate cosine similarity between adjacent sentences."""

import numpy as np


def adjacent_similarities(embeddings: np.ndarray) -> list[float]:
    """Compare each sentence with the next sentence."""
    embeddings = np.asarray(embeddings, dtype=np.float32)

    if embeddings.ndim != 2:
        raise ValueError("Embeddings must be a two-dimensional array.")

    if len(embeddings) < 2:
        return []

    norms = np.linalg.norm(embeddings, axis=1)

    if np.any(norms == 0):
        raise ValueError("Embeddings cannot contain zero vectors.")

    normalized = embeddings / norms[:, np.newaxis]

    scores = np.sum(
        normalized[:-1] * normalized[1:],
        axis=1,
    )

    return scores.tolist()
