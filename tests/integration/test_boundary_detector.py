
"""Test semantic boundary detection."""

import pytest

from dms.services.ingestion.chunking.boundary_detector import BoundaryDetector


def test_detect_topic_boundary():
    detector = BoundaryDetector(0.55)

    assert detector.detect([0.91, 0.82, 0.31, 0.88]) == [3]


def test_no_boundaries():
    detector = BoundaryDetector()

    assert detector.detect([0.91, 0.82, 0.88]) == []


def test_all_boundaries():
    detector = BoundaryDetector()

    assert detector.detect([0.20, 0.30]) == [1, 2]


def test_invalid_threshold():
    with pytest.raises(ValueError):
        BoundaryDetector(1.5)
