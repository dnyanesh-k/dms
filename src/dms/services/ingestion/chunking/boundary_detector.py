
"""Detect semantic boundaries from similarity scores."""


class BoundaryDetector:
    """Identify topic changes between adjacent sentences."""

    def __init__(self, similarity_threshold: float = 0.55):
        if not -1.0 <= similarity_threshold <= 1.0:
            raise ValueError("Similarity threshold must be between -1 and 1.")

        self.similarity_threshold = similarity_threshold

    def detect(self, similarities: list[float]) -> list[int]:
        """Return indexes where new chunks should begin."""
        return [
            index + 1
            for index, score in enumerate(similarities)
            if score < self.similarity_threshold
        ]
# Examples
# Similarity scores:
# Sentence 1 → 2: 0.91
# Sentence 2 → 3: 0.82
# Sentence 3 → 4: 0.31
# Sentence 4 → 5: 0.88
# Boundary detected before sentence 4.  