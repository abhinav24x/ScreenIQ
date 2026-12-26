from unittest.mock import patch

import pytest
from fastapi import HTTPException

from app.ai.contracts import GeneratedQuestions, QuestionEvidence, RelevanceReview
from app.ai.service import generate_questions
from app.core.config import settings
from app.schemas.screening import Requirements
from test_screening import client


def approved(quote):
    return RelevanceReview(acceptable=True, evidence=[
        QuestionEvidence(question_index=0, quote=quote, rationale="The brief supports this question.")
    ])


@pytest.mark.parametrize(("title", "brief", "skill"), [
    ("Junior Python Developer", "Build Python REST APIs with SQL. Entry-level role.", "Python REST APIs"),
    ("Digital Marketing Specialist", "Plan SEO campaigns and analyze social media performance.", "SEO campaigns"),
    ("Accountant", "Prepare financial statements and reconcile accounts.", "account reconciliation"),
    ("AI/ML Engineer", "Train and evaluate machine learning models.", "machine learning models"),
    ("Customer Support Representative", "Resolve customer issues and document support cases.", "support cases"),
    ("Developer", "Maintain Python services for a junior team.", "Python services"),
    ("Developer", "Build browser interfaces using TypeScript. Senior role.", "TypeScript interfaces"),
])
def test_job_context_is_sent_to_generation_and_review(monkeypatch, title, brief, skill):
    monkeypatch.setattr(settings, "ai_mode", "groq")
    calls = []

    def request(prompt, data, schema):
        calls.append((data, schema))
        if schema is GeneratedQuestions:
            return GeneratedQuestions(questions=[{"text": f"Describe your experience with {skill}.",
                                                  "answer_type": "long_text"}])
        assert schema is RelevanceReview
        assert data["questions"][0]["text"].endswith(f"{skill}.")
        return approved(brief)

    with patch("app.ai.service.groq.request_json", side_effect=request):
        generate_questions(title, Requirements(mandatory=[skill], max_questions=1), brief=brief)
    assert len(calls) == 2
    for data, _ in calls:
        assert data["title"] == title
        assert data["brief"] == brief
        assert data["requirements"]["mandatory"] == [skill]


def test_consecutive_jobs_have_separate_context(monkeypatch):
    monkeypatch.setattr(settings, "ai_mode", "groq")
    contexts = []

    def request(prompt, data, schema):
        if schema is GeneratedQuestions:
            contexts.append(data)
            return GeneratedQuestions(questions=[{"text": "Describe a relevant project.", "answer_type": "long_text"}])
        return approved(data["brief"])

    with patch("app.ai.service.groq.request_json", side_effect=request):
        generate_questions("Developer", Requirements(mandatory=["Python"], max_questions=1), brief="Build Python services.")
        generate_questions("Developer", Requirements(mandatory=["TypeScript"], max_questions=1), brief="Build TypeScript interfaces.")
    assert contexts[0]["brief"] == "Build Python services."
    assert contexts[1]["brief"] == "Build TypeScript interfaces."
    assert "Python" not in str(contexts[1])


def test_rejected_questions_are_not_saved(client, monkeypatch):
    monkeypatch.setattr(settings, "ai_mode", "groq")
    job = client.post("/api/jobs", json={"title": "Junior Python Developer",
                                        "brief": "Build Python APIs.",
                                        "requirements": {"mandatory": ["Python APIs"], "max_questions": 1}}).json()

    def request(prompt, data, schema):
        if schema is GeneratedQuestions:
            return GeneratedQuestions(questions=[{"text": "Describe banking transactions.", "answer_type": "long_text"}])
        return RelevanceReview(acceptable=False, issues=["Banking is unsupported by the brief."])

    with patch("app.ai.service.groq.request_json", side_effect=request) as model:
        response = client.post(f"/api/jobs/{job['id']}/generate-questions")
    assert response.status_code == 422
    assert model.call_count == 6
    assert client.get(f"/api/jobs/{job['id']}").json()["questions"] == []


def test_missing_brief_and_provider_failure(monkeypatch):
    monkeypatch.setattr(settings, "ai_mode", "groq")
    with pytest.raises(HTTPException) as exc:
        generate_questions("Developer", Requirements())
    assert exc.value.status_code == 422
    with patch("app.ai.service.groq.request_json", side_effect=HTTPException(503, "Provider unavailable")):
        with pytest.raises(HTTPException) as exc:
            generate_questions("Developer", Requirements(max_questions=1), brief="Build Python services.")
    assert exc.value.status_code == 503


def test_invented_evidence_is_rejected(monkeypatch):
    monkeypatch.setattr(settings, "ai_mode", "groq")
    generated = GeneratedQuestions(questions=[{"text": "Describe banking work.", "answer_type": "long_text"}])
    with patch("app.ai.service.groq.request_json", side_effect=[generated, approved("banking experience")]):
        with pytest.raises(HTTPException) as exc:
            generate_questions("Developer", Requirements(max_questions=1), brief="Build Python services.")
    assert exc.value.status_code == 422
    assert "evidence" in exc.value.detail
