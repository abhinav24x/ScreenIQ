from unittest.mock import patch

import pytest

from app.core.config import settings
from app.rules.completion import completion_summary, has_response
from test_screening import client


def make_session(client, questions=None, requirements=None):
    questions = questions or [{"text": f"Describe example {i + 1}.", "answer_type": "long_text"} for i in range(5)]
    job = client.post("/api/jobs", json={"title": "Fictional role", "requirements": requirements or {}}).json()
    assert client.put(f"/api/jobs/{job['id']}/questions", json={"questions": questions}).status_code == 200
    assert client.post(f"/api/jobs/{job['id']}/publish").status_code == 200
    return client.post(f"/api/screenings/{job['id']}", json={"name": "Fictional"}).json()


def submit(client, session, values):
    for value in values:
        payload = {"question_id": session["next_question"]["id"]}
        if value != "MISSING_FIELD":
            payload["value"] = value
        response = client.post(f"/api/applications/{session['id']}/answers", json=payload)
        assert response.status_code == 200, response.text
        session = response.json()
    return session


def report_for(client, session):
    return client.get(f"/api/candidates/{session['id']}").json()["report"]


@pytest.mark.parametrize(("values", "answered", "outcome"), [
    (["Relevant example"] * 5, 5, "needs_review"),
    (["Poor explanation"] * 5, 5, "needs_review"),
    (["One answer", "", "  ", None, "MISSING_FIELD"], 1, "does_not_meet"),
    (["", "  ", None, "MISSING_FIELD", "\n"], 0, "does_not_meet"),
    (["One", "Two", "Three", "  ", "\n"], 3, "needs_review"),
    (["I don't know"] * 5, 5, "needs_review"),
    (["N/A", "Nil", "N/A", "Nil", "N/A"], 5, "needs_review"),
    (["Unrelated answer"] * 5, 5, "needs_review"),
    (["One", "Two", "", "", ""], 2, "does_not_meet"),
])
def test_completion_cases(client, monkeypatch, values, answered, outcome):
    monkeypatch.setattr(settings, "min_completion_percent", 60)
    session = submit(client, make_session(client), values)
    report = report_for(client, session)
    assert session["status"] == "complete"
    assert report["completion"] == {"answered": answered, "total": 5, "percentage": answered * 20,
                                    "minimum_percent": 60, "meets_threshold": answered >= 3}
    assert report["outcome"] == outcome
    assert len(report["responses"]) == 5


def test_configured_threshold_and_explicit_rule_failure(client, monkeypatch):
    monkeypatch.setattr(settings, "min_completion_percent", 80)
    questions = [{"text": "Can you work weekends?", "answer_type": "yes_no", "signal": "weekends"}]
    questions += [{"text": f"Describe example {i}.", "answer_type": "long_text"} for i in range(4)]
    session = make_session(client, questions, {"rules": {"require_weekends": True}})
    session = submit(client, session, [False, "A", "B", "C", "D"])
    report = report_for(client, session)
    assert report["completion"]["percentage"] == 100
    assert report["outcome"] == "does_not_meet"
    session = make_session(client)
    session = submit(client, session, ["A", "B", "C", "", ""])
    assert report_for(client, session)["outcome"] == "does_not_meet"


def test_open_answer_screening_waits_for_relevance_evaluation(client):
    questions = [{"text": "Can you work weekends?", "answer_type": "yes_no", "signal": "weekends"}]
    questions += [{"text": f"Describe example {i}.", "answer_type": "long_text"} for i in range(4)]
    session = submit(client, make_session(client, questions, {"rules": {"require_weekends": True}}),
                     [True, "Relevant example A", "Relevant example B", "Relevant example C", "Relevant example D"])
    report = report_for(client, session)
    assert report["outcome"] == "needs_review"
    assert next(c for c in report["checks"] if c["rule"] == "answer_relevance")["state"] == "review"


@pytest.mark.parametrize("answer", ["I don't know", "N/A", "Nil", "Unrelated answer"])
def test_explicit_responses_reach_qualitative_review(client, answer):
    session = submit(client, make_session(client), [answer] * 5)
    def assess(sources, provider=None):
        assert len(sources) == 5
        assert all(source["answer"] == answer for source in sources)
        return {"status": "complete", "assessments": [], "provider": "development"}
    with patch("app.services.evaluation.evaluate_answers", side_effect=assess):
        response = client.post(f"/api/candidates/{session['id']}/evaluate")
    assert response.status_code == 200
    report = response.json()["report"]
    assert report["completion"]["percentage"] == 100
    assert report["outcome"] == "needs_review"


def test_only_applicable_branches_count(client):
    questions = [
        {"text": "Do you have experience?", "answer_type": "yes_no"},
        {"text": "Describe that experience.", "answer_type": "long_text",
         "branch": {"question_position": 0, "equals": True}},
        {"text": "Describe your interests.", "answer_type": "long_text"},
    ]
    session = submit(client, make_session(client, questions), [False, "Learning"])
    report = report_for(client, session)
    assert report["completion"]["total"] == 2
    assert report["completion"]["percentage"] == 100


def test_finish_early_and_skip_ai_for_incomplete(client):
    session = submit(client, make_session(client), ["One answer"])
    response = client.post(f"/api/applications/{session['id']}/finish")
    assert response.status_code == 200
    assert response.json()["next_question"] is None
    assert response.json()["status"] == "complete"
    report = report_for(client, session)
    assert report["outcome"] == "does_not_meet"
    assert report["completion"]["answered"] == 1
    assert report["qualitative"]["reason"] == "incomplete_screening"
    with patch("app.services.evaluation.evaluate_answers", side_effect=AssertionError("No AI for incomplete screening")):
        checked = client.post(f"/api/candidates/{session['id']}/evaluate")
    assert checked.status_code == 200
    assert checked.json()["report"]["outcome"] == "does_not_meet"
    assert client.post(f"/api/applications/{session['id']}/finish").status_code == 409


def test_structured_missing_fields_and_short_values(client):
    questions = [{"text": "Grouped", "answer_type": "structured", "fields": [
        {"key": "a", "label": "First", "answer_type": "short_text"},
        {"key": "b", "label": "Second", "answer_type": "yes_no"}]},
        {"text": "Next", "answer_type": "numeric"}]
    session = submit(client, make_session(client, questions), [{"a": "N/A"}, 0])
    report = report_for(client, session)
    assert report["completion"]["answered"] == 1
    assert report["completion"]["percentage"] == 50
    assert report["outcome"] == "does_not_meet"
    assert has_response(False) and has_response(0) and has_response("x")
    assert not has_response(None) and not has_response(" \n ")


def test_recheck_older_report_without_ai(client):
    # Simulate a report saved before completion checks existed.
    with patch("app.services.screening.apply_completion_policy", side_effect=lambda result, summary: result):
        session = submit(client, make_session(client), ["One", None, None, None, None])
    assert report_for(client, session)["outcome"] == "needs_review"
    assert "completion" not in report_for(client, session)
    response = client.post(f"/api/candidates/{session['id']}/check-completion")
    assert response.status_code == 200
    report = response.json()["report"]
    assert report["outcome"] == "does_not_meet"
    assert report["completion"]["percentage"] == 20
    again = client.post(f"/api/candidates/{session['id']}/check-completion").json()["report"]
    assert sum(check["rule"] == "completion" for check in again["checks"]) == 1
