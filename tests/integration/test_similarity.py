
"""Test adjacent sentence similarity."""

import numpy as np
import pytest

from dms.services.ingestion.chunking.similarity import adjacent_similarities


def test_adjacent_similarities():
    embeddings = np.array([
        [1.0, 0.0],
        [1.0, 0.0],
        [0.0, 1.0],
    ])

    scores = adjacent_similarities(embeddings)

    assert len(scores) == 2
    assert scores[0] == pytest.approx(1.0)
    assert scores[1] == pytest.approx(0.0)


def test_single_sentence():
    assert adjacent_similarities(np.array([[1.0, 0.0]])) == []


def test_unnormalized_embeddings():
    embeddings = np.array([
        [2.0, 0.0],
        [4.0, 0.0],
    ])

    assert adjacent_similarities(embeddings)[0] == pytest.approx(1.0)


def test_zero_vector_rejected():
    with pytest.raises(ValueError, match="zero vectors"):
        adjacent_similarities(np.array([
            [0.0, 0.0],
            [1.0, 0.0],
        ]))
