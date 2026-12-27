from datetime import datetime, timedelta, timezone

import pytest

from app.rules.response_integrity import IntegrityThresholds, ResponseActivity, elapsed_seconds, summarize_integrity

START = datetime(2026, 1, 1, tzinfo=timezone.utc)


def activity(index, seconds=None, pastes=0, largest=None):
    return ResponseActivity(
        question_id=str(index), paste_count=pastes, largest_paste_characters=largest,
        displayed_at=START if seconds is not None else None,
        first_interaction_at=START + timedelta(seconds=1) if seconds and seconds >= 1 else None,
        submitted_at=START + timedelta(seconds=seconds) if seconds is not None else None,
    )


def test_normal_and_long_responses():
    result = summarize_integrity([activity(1, 40), activity(2, 300)], IntegrityThresholds())
    assert result["label"] == "No indicators detected"
    assert result["questions"][1]["response_seconds"] == 300
    assert result["questions"][0]["interaction_seconds"] == 39


def test_paste_and_multiple_pastes():
    result = summarize_integrity([activity(1, 40, 1, 10), activity(2, 50, 3, 500)], IntegrityThresholds())
    assert result["total_paste_events"] == 4
    assert result["label"] == "Review recommended"
    assert {flag["code"] for flag in result["questions"][1]["flags"]} == {"paste", "multiple_pastes", "large_paste"}
    assert summarize_integrity([activity(1, 40, 1, 10)], IntegrityThresholds())["label"] == "Activity detected"


def test_fast_and_similar_timing():
    result = summarize_integrity([activity(i, seconds) for i, seconds in enumerate([2, 2.5, 3])],
                                 IntegrityThresholds())
    assert {flag["code"] for flag in result["session_flags"]} == {"repeated_fast", "similar_timing"}
    assert result["label"] == "Review recommended"


def test_missing_or_invalid_times_and_unanswered():
    assert elapsed_seconds(START, START - timedelta(seconds=1)) is None
    assert elapsed_seconds(START, datetime(2026, 1, 1)) is None
    result = summarize_integrity([activity(1)], IntegrityThresholds())
    assert result["questions"][0]["response_seconds"] is None
    assert result["label"] == "No indicators detected"


def test_thresholds_are_configurable():
    thresholds = IntegrityThresholds(fast_seconds=10, large_paste_characters=100)
    result = summarize_integrity([activity(1, 8, 1, 100)], thresholds)
    assert {flag["code"] for flag in result["questions"][0]["flags"]} == {"paste", "large_paste", "fast"}
    with pytest.raises(ValueError):
        IntegrityThresholds(fast_seconds=-1)
