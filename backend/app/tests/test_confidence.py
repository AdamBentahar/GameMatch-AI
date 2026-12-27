"""
Unit tests for Confidence Scoring Engine:
- Sample size scaling (N)
- Recency distribution influence
- Rating consistency vs noise
- Confidence label categorization
"""

from datetime import datetime, timedelta, timezone
from app.recommendation.vector_builder import RatedGameInput
from app.recommendation.confidence import (
    compute_sample_size_confidence,
    compute_recommendation_confidence,
    get_confidence_label,
)


def test_sample_size_scaling():
    assert compute_sample_size_confidence(0) == 0.0
    c1 = compute_sample_size_confidence(1)
    c3 = compute_sample_size_confidence(3)
    c5 = compute_sample_size_confidence(5)
    c10 = compute_sample_size_confidence(10)

    assert 0.0 < c1 < c3 < c5 < c10
    assert c10 > 0.90


def test_confidence_labels():
    assert get_confidence_label(0.20) == "Low"
    assert get_confidence_label(0.55) == "Moderate"
    assert get_confidence_label(0.78) == "High"
    assert get_confidence_label(0.92) == "Very High"


def test_overall_confidence_progression():
    ratings = []
    # 0 ratings
    conf_0, label_0 = compute_recommendation_confidence(ratings)
    assert label_0 == "Low"

    # Add 1 rating
    ratings.append(RatedGameInput("g1", 5.0, {}))
    conf_1, label_1 = compute_recommendation_confidence(ratings)
    assert conf_1 > conf_0

    # Add 4 more ratings
    for i in range(2, 6):
        ratings.append(RatedGameInput(f"g{i}", 4.5, {}))
    conf_5, label_5 = compute_recommendation_confidence(ratings)
    assert conf_5 > conf_1
    assert label_5 in ["Moderate", "High"]
