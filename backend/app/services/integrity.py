"""Temporary, process-local response activity. Never written to the database."""
from collections import OrderedDict
from threading import Lock
from time import monotonic

from app.rules.response_integrity import IntegrityThresholds, ResponseActivity, summarize_integrity
from app.schemas.screening import AnswerActivity


class TemporaryIntegrity:
    def __init__(self, ttl_seconds: float = 7200, capacity: int = 1000):
        self.ttl = ttl_seconds
        self.capacity = capacity
        self.entries = OrderedDict()
        self.lock = Lock()

    def record(self, candidate_id: str, question_id: str, activity: AnswerActivity | None):
        with self.lock:
            now = monotonic()
            self._expire(now)
            _, questions = self.entries.pop(candidate_id, (now, {}))
            questions[question_id] = (ResponseActivity(question_id=question_id, **activity.model_dump())
                                      if activity is not None else None)
            self.entries[candidate_id] = (now, questions)
            while len(self.entries) > self.capacity:
                self.entries.popitem(last=False)

    def _expire(self, now):
        while self.entries and now - next(iter(self.entries.values()))[0] >= self.ttl:
            self.entries.popitem(last=False)

    def report(self, candidate_id: str, question_ids: list[str], thresholds: IntegrityThresholds):
        with self.lock:
            self._expire(monotonic())
            entry = self.entries.get(candidate_id)
            if entry is None:
                return None
            recorded = dict(entry[1])
        activities = [recorded.get(qid) or ResponseActivity(question_id=qid) for qid in question_ids]
        result = summarize_integrity(activities, thresholds)
        for question, activity in zip(result['questions'], activities):
            if (activity.displayed_at is None or activity.first_interaction_at is None
                    or activity.submitted_at is None or question['response_seconds'] is None):
                question['flags'].append({'code': 'missing_timing', 'reason': 'Timing information is missing or incomplete.'})
                result['label'] = 'Review recommended'
        return result


temporary_integrity = TemporaryIntegrity()
