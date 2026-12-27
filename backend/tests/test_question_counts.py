from unittest.mock import patch

import pytest

from app.ai.contracts import ExtractedBrief, GeneratedQuestions, QuestionEvidence, RelevanceReview
from app.core.config import settings
from app.schemas.screening import Requirements
from test_screening import client


def update_body(job):
    return {key: job[key] for key in ("title", "company", "location", "brief", "requirements")}


def generated(count):
    return GeneratedQuestions(questions=[
        {"text": f"Describe work on competency {i + 1}.", "answer_type": "long_text"}
        for i in range(count)
    ])


def review(count):
    return RelevanceReview(acceptable=True, evidence=[
        QuestionEvidence(question_index=i, quote="Build Python APIs", rationale="Relevant to the role.")
        for i in range(count)
    ])


def test_project_counts_are_independent_and_default_to_five(client, monkeypatch):
    monkeypatch.setattr(settings, "ai_mode", "development")
    jobs = []
    for count in (None, 8, 10):
        body = {"title": "Developer", "brief": "Build Python APIs."}
        if count is not None:
            body["requirements"] = {"max_questions": count}
        response = client.post("/api/jobs", json=body)
        assert response.status_code == 201
        job = response.json()
        expected = count or 5
        assert job["requirements"]["max_questions"] == expected
        response = client.post(f"/api/jobs/{job['id']}/generate-questions")
        assert response.status_code == 200, response.text
        assert len(response.json()["job"]["questions"]) == expected
        jobs.append(response.json()["job"])
    body = update_body(jobs[1])
    body["requirements"]["max_questions"] = 9
    assert client.put(f"/api/jobs/{jobs[1]['id']}", json=body).status_code == 200
    assert client.get(f"/api/jobs/{jobs[0]['id']}").json()["requirements"]["max_questions"] == 5
    assert client.get(f"/api/jobs/{jobs[2]['id']}").json()["requirements"]["max_questions"] == 10


@pytest.mark.parametrize("count", [5, 8, 10])
def test_provider_receives_exact_count_and_result_is_saved(client, monkeypatch, count):
    monkeypatch.setattr(settings, "ai_mode", "groq")
    job = client.post("/api/jobs", json={"title": "Developer", "brief": "Build Python APIs.",
        "requirements": {"max_questions": count}}).json()
    calls = []

    def request(prompt, data, schema):
        calls.append(data)
        return generated(count) if schema is GeneratedQuestions else review(count)

    with patch("app.ai.service.groq.request_json", side_effect=request):
        response = client.post(f"/api/jobs/{job['id']}/generate-questions")
    assert response.status_code == 200, response.text
    assert len(response.json()["job"]["questions"]) == count
    assert calls[0]["requested_question_count"] == count
    assert calls[1]["requested_question_count"] == count


@pytest.mark.parametrize("wrong_count", [1])
def test_wrong_count_retries_without_saving_partial_questions(client, monkeypatch, wrong_count):
    monkeypatch.setattr(settings, "ai_mode", "groq")
    job = client.post("/api/jobs", json={"title": "Developer", "brief": "Build Python APIs.",
        "requirements": {"max_questions": 2}}).json()
    with patch("app.ai.service.groq.request_json", return_value=generated(wrong_count)) as model:
        response = client.post(f"/api/jobs/{job['id']}/generate-questions")
    assert response.status_code == 422
    assert "Expected exactly 2" in response.json()["detail"]
    assert model.call_count == 3
    assert client.get(f"/api/jobs/{job['id']}").json()["questions"] == []


def test_overproduced_questions_are_trimmed_to_requested_count(client, monkeypatch):
    monkeypatch.setattr(settings, "ai_mode", "groq")
    job = client.post("/api/jobs", json={"title": "Developer", "brief": "Build Python APIs.",
        "requirements": {"max_questions": 5}}).json()
    with patch("app.ai.service.groq.request_json", side_effect=[generated(8), review(5)]) as model:
        response = client.post(f"/api/jobs/{job['id']}/generate-questions")
    assert response.status_code == 200, response.text
    assert len(response.json()["job"]["questions"]) == 5
    assert model.call_count == 2
    assert len(model.call_args_list[1].args[1]["questions"]) == 5


def test_count_retry_can_recover(client, monkeypatch):
    monkeypatch.setattr(settings, "ai_mode", "groq")
    job = client.post("/api/jobs", json={"title": "Developer", "brief": "Build Python APIs.",
        "requirements": {"max_questions": 2}}).json()
    with patch("app.ai.service.groq.request_json", side_effect=[generated(1), generated(2), review(2)]) as model:
        response = client.post(f"/api/jobs/{job['id']}/generate-questions")
    assert response.status_code == 200
    assert len(response.json()["job"]["questions"]) == 2
    assert "Expected exactly 2" in model.call_args_list[1].args[1]["validation_feedback"]


def test_duplicate_questions_are_rejected(client, monkeypatch):
    monkeypatch.setattr(settings, "ai_mode", "groq")
    job = client.post("/api/jobs", json={"title": "Developer", "brief": "Build Python APIs.",
        "requirements": {"max_questions": 2}}).json()
    duplicate = GeneratedQuestions(questions=[
        {"text": "Describe your Python work.", "answer_type": "long_text"},
        {"text": "Describe your Python work!", "answer_type": "long_text"},
    ])
    with patch("app.ai.service.groq.request_json", return_value=duplicate):
        response = client.post(f"/api/jobs/{job['id']}/generate-questions")
    assert response.status_code == 422
    assert "duplicate" in response.json()["detail"]


def test_reanalysis_preserves_saved_count(client, monkeypatch):
    job = client.post("/api/jobs", json={"title": "Developer", "brief": "Build Python APIs.",
        "requirements": {"max_questions": 8}}).json()
    extracted = ExtractedBrief(title="Developer", company="", location="",
                               requirements=Requirements(max_questions=5))
    with patch("app.api.ai.extract_brief", return_value=extracted):
        response = client.post(f"/api/jobs/{job['id']}/analyze")
    assert response.status_code == 200
    assert response.json()["job"]["requirements"]["max_questions"] == 8


def test_safety_ceiling_does_not_rewrite_stored_count(client, monkeypatch):
    job = client.post("/api/jobs", json={"title": "Developer", "brief": "Build Python APIs.",
        "requirements": {"max_questions": 10}}).json()
    monkeypatch.setattr(settings, "question_safety_max", 5)
    assert client.get("/api/ai/status").json()["question_safety_max"] == 5
    assert client.get(f"/api/jobs/{job['id']}").json()["requirements"]["max_questions"] == 10
    assert client.post(f"/api/jobs/{job['id']}/generate-questions").status_code == 422
    assert client.post("/api/jobs", json={"title": "Other", "requirements": {"max_questions": 6}}).status_code == 422


def test_default_new_brief_count_and_later_branch_positions(client):
    extracted = ExtractedBrief(title="Developer", company="", location="",
                               requirements=Requirements(max_questions=8))
    with patch("app.api.ai.extract_brief", return_value=extracted):
        job = client.post("/api/briefs/analyze", json={"brief": "Build Python APIs."}).json()["job"]
    assert job["requirements"]["max_questions"] == 5
    body = update_body(job)
    body["requirements"]["max_questions"] = 8
    assert client.put(f"/api/jobs/{job['id']}", json=body).status_code == 200
    questions = [{"text": f"Question {i}", "answer_type": "yes_no"} for i in range(8)]
    questions[7]["branch"] = {"question_position": 6, "equals": True}
    assert client.put(f"/api/jobs/{job['id']}/questions", json={"questions": questions}).status_code == 200
