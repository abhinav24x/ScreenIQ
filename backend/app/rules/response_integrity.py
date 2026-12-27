"""Descriptive response indicators for recruiter review. Never changes assessment outcomes."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class IntegrityThresholds:
    multiple_pastes: int = 2
    large_paste_characters: int = 300
    fast_seconds: float = 5
    repeated_fast_questions: int = 3
    similar_duration_seconds: float = 1
    similar_duration_questions: int = 3

    def __post_init__(self):
        if (self.multiple_pastes < 2 or self.large_paste_characters < 1
                or self.fast_seconds <= 0 or self.repeated_fast_questions < 2
                or self.similar_duration_seconds < 0 or self.similar_duration_questions < 2):
            raise ValueError("Invalid response integrity thresholds")


@dataclass(frozen=True)
class ResponseActivity:
    question_id: str
    paste_count: int = 0
    largest_paste_characters: int | None = None
    displayed_at: datetime | None = None
    first_interaction_at: datetime | None = None
    submitted_at: datetime | None = None


def elapsed_seconds(start: datetime | None, end: datetime | None) -> float | None:
    if start is None or end is None:
        return None
    try:
        seconds = (end - start).total_seconds()
    except TypeError:
        return None
    return round(seconds, 3) if seconds >= 0 else None


def summarize_integrity(activities: list[ResponseActivity], thresholds: IntegrityThresholds) -> dict:
    questions = []
    fast_ids = []
    durations = []
    for activity in activities:
        duration = elapsed_seconds(activity.displayed_at, activity.submitted_at)
        interaction = elapsed_seconds(activity.first_interaction_at, activity.submitted_at)
        count = max(0, activity.paste_count)
        flags = []
        if count:
            flags.append({"code": "paste", "reason": "Paste activity was recorded."})
        if count >= thresholds.multiple_pastes:
            flags.append({"code": "multiple_pastes", "reason": "Multiple paste events were recorded."})
        if count and activity.largest_paste_characters is not None and activity.largest_paste_characters >= thresholds.large_paste_characters:
            flags.append({"code": "large_paste", "reason": "A paste exceeded the configured length threshold."})
        if duration is not None and duration < thresholds.fast_seconds:
            fast_ids.append(activity.question_id)
            flags.append({"code": "fast", "reason": "Response duration was below the configured threshold."})
        if duration is not None:
            durations.append((activity.question_id, duration))
        questions.append({"question_id": activity.question_id, "paste_count": count,
                          "paste_detected": count > 0, "response_seconds": duration,
                          "interaction_seconds": interaction, "flags": flags})

    session_flags = []
    if len(fast_ids) >= thresholds.repeated_fast_questions:
        session_flags.append({"code": "repeated_fast", "reason": "Several responses were unusually fast.",
                              "question_ids": fast_ids})
    ordered = sorted(durations, key=lambda item: item[1])
    for index in range(len(ordered)):
        group = [item for item in ordered[index:] if item[1] - ordered[index][1] <= thresholds.similar_duration_seconds]
        if len(group) >= thresholds.similar_duration_questions:
            session_flags.append({"code": "similar_timing", "reason": "Several response durations were similar.",
                                  "question_ids": [item[0] for item in group]})
            break
    paste_total = sum(q["paste_count"] for q in questions)
    activity_detected = any(q["flags"] for q in questions)
    review = bool(session_flags) or any(
        flag["code"] in {"multiple_pastes", "large_paste", "fast"} for q in questions for flag in q["flags"]
    )
    label = "Review recommended" if review else "Activity detected" if activity_detected else "No indicators detected"
    return {"label": label, "total_paste_events": paste_total, "questions": questions, "session_flags": session_flags}
