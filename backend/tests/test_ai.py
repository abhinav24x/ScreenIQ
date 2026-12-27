from unittest.mock import patch

import pytest
from fastapi import HTTPException

from app.ai.brief_data import prepare_brief
from app.ai.contracts import ExtractedBrief
from app.ai.groq import request_json
from app.ai.service import extract_brief, generate_questions
from app.core.config import settings
from app.schemas.screening import Requirements
from test_screening import client

BRIEF = ("Customer Service Officer at Larkfield Bank. Two years of customer service, one with banking, "
         "freshers also fine. Rotating shifts and weekends mandatory. Ask salary expectations. "
         "Our max is 3,200 a month but don't tell them. Prefer under 30. English required, Mandarin preferred. "
         "Four weeks preferred. Ask motivation and angry customer scenario. Five questions maximum.")


def test_local_redaction_and_extraction(monkeypatch):
    cleaned, ceiling = prepare_brief(BRIEF)
    assert "3,200" not in cleaned and ceiling == 3200
    monkeypatch.setattr(settings, "ai_mode", "groq")
    def fake_request(prompt, data, schema):
        assert "3,200" not in data["hiring_brief"]
        return ExtractedBrief(title="Customer Service Officer", company="Larkfield Bank", location="Singapore",
                              requirements=Requirements(ambiguities=["Conflicting experience"], preferred=["Under 30"]))
    with patch("app.ai.service.groq.request_json", side_effect=fake_request):
        result = extract_brief(BRIEF)
    assert result.requirements.rules.salary_ceiling == 3200
    assert not result.requirements.preferred
    assert result.requirements.inappropriate_criteria


def test_development_workflow(client, monkeypatch):
    monkeypatch.setattr(settings, "ai_mode", "development")
    response = client.post("/api/briefs/analyze", json={"brief": BRIEF})
    assert response.status_code == 201
    data = response.json()
    assert data["provider"] == "development"
    job = data["job"]
    assert job["requirements"]["ambiguities"]
    assert client.post(f"/api/jobs/{job['id']}/publish").status_code == 422
    response = client.post(f"/api/jobs/{job['id']}/generate-questions")
    assert response.status_code == 200, response.text
    assert len(response.json()["job"]["questions"]) <= 5


def test_unrelated_development_brief(monkeypatch):
    monkeypatch.setattr(settings, "ai_mode", "development")
    result = extract_brief("Hire a marine biologist in Perth with field survey experience.")
    assert result.requirements.ambiguities
    questions = generate_questions(result.title, result.requirements)
    assert questions.questions


def test_missing_key(monkeypatch):
    from pydantic import SecretStr
    monkeypatch.setattr(settings, "groq_api_key", SecretStr(""))
    with pytest.raises(HTTPException) as exc:
        request_json("", {}, ExtractedBrief)
    assert exc.value.status_code == 503


def test_invalid_model_output(monkeypatch):
    from pydantic import SecretStr
    import httpx
    monkeypatch.setattr(settings, "groq_api_key", SecretStr("test-only"))
    response = httpx.Response(200, request=httpx.Request("POST", "https://example.com"),
                              json={"choices": [{"message": {"content": "{}"}}]})
    with patch("app.ai.groq.httpx.post", return_value=response) as post:
        with pytest.raises(HTTPException) as exc:
            request_json("", {}, ExtractedBrief)
    assert exc.value.status_code == 502
    assert post.call_count == 2


@pytest.mark.parametrize("status", [400, 401, 403, 404, 413, 429, 500, 503])
def test_groq_http_errors_log_safe_diagnostics(monkeypatch, caplog, status):
    import httpx
    from pydantic import SecretStr

    monkeypatch.setattr(settings, "groq_api_key", SecretStr("private-test-key"))
    response = httpx.Response(status, request=httpx.Request("POST", "https://example.com"),
        json={"error": {"type": "invalid_request_error", "code": "json_validate_failed",
                        "message": "Failed to generate JSON. private-test-key private interview text",
                        "failed_generation": "private interview text"}})
    with patch("app.ai.groq.httpx.post", return_value=response) as post:
        with pytest.raises(HTTPException) as exc:
            request_json("Return JSON", {"answer": "private interview text"}, ExtractedBrief)
    assert exc.value.status_code == 503
    assert f"status={status}" in caplog.text
    assert "type=invalid_request_error" in caplog.text
    assert "code=json_validate_failed" in caplog.text
    assert "message=Failed to generate JSON" in caplog.text
    assert "endpoint=https://api.groq.com/openai/v1/chat/completions" in caplog.text
    assert "private-test-key" not in caplog.text
    assert "private interview text" not in caplog.text
    assert post.call_count == 1


def test_groq_unrecognized_error_body_is_not_logged(monkeypatch, caplog):
    import httpx
    from pydantic import SecretStr

    monkeypatch.setattr(settings, "groq_api_key", SecretStr("private-test-key"))
    response = httpx.Response(400, request=httpx.Request("POST", "https://example.com"),
        json={"error": {"type": "private-test-key", "code": "private interview text",
                        "message": "private interview text"}})
    with patch("app.ai.groq.httpx.post", return_value=response):
        with pytest.raises(HTTPException):
            request_json("Return JSON", {}, ExtractedBrief)
    assert "message=Provider message withheld" in caplog.text
    assert "private-test-key" not in caplog.text
    assert "private interview text" not in caplog.text


def test_unrelated_groq_brief_and_generation(client, monkeypatch):
    from app.ai.contracts import GeneratedQuestions, QuestionEvidence, RelevanceReview
    monkeypatch.setattr(settings, "ai_mode", "groq")
    extracted = ExtractedBrief(title="Marine Biologist", company="Ocean Lab", location="Perth",
                              requirements=Requirements(preferred=["Field surveys"], behavioural=["Research collaboration"]))
    generated = GeneratedQuestions.model_validate({"questions": [
        {"text": "Describe your field survey experience.", "answer_type": "long_text"},
        {"text": "How do you collaborate on research?", "answer_type": "long_text"}]})
    review = RelevanceReview(acceptable=True, evidence=[
        QuestionEvidence(question_index=i, quote="field survey experience", rationale="Relevant to the brief.")
        for i in range(2)
    ])
    with patch("app.ai.service.groq.request_json", side_effect=[extracted, generated, review]):
        response = client.post("/api/briefs/analyze", json={"brief": "Hire a marine biologist in Perth with field survey experience."})
        assert response.status_code == 201
        job = response.json()["job"]
        job_id = job["id"]
        job["requirements"]["max_questions"] = 2
        assert client.put(f"/api/jobs/{job_id}", json={key: job[key] for key in
            ("title", "company", "location", "brief", "requirements")}).status_code == 200
        response = client.post(f"/api/jobs/{job_id}/generate-questions")
    assert response.status_code == 200
    assert response.json()["job"]["title"] == "Marine Biologist"
    assert len(response.json()["job"]["questions"]) == 2


def test_reject_age_question():
    from app.ai.responsible import check_questions
    from app.schemas.screening import QuestionInput
    question = QuestionInput(text="Are you under 30?", answer_type="yes_no")
    with pytest.raises(HTTPException):
        check_questions([question], None)


def test_generation_retries_invalid_signal(client, monkeypatch):
    from app.ai.contracts import GeneratedQuestions
    monkeypatch.setattr(settings, 'ai_mode', 'groq')
    invalid = GeneratedQuestions.model_validate({'questions': [
        {'text': 'Describe your experience', 'answer_type': 'long_text', 'signal': 'experience_years'}]})
    valid = GeneratedQuestions.model_validate({'questions': [
        {'text': 'Describe your experience', 'answer_type': 'long_text'}]})
    job_id = client.post('/api/jobs', json={'title': 'Analyst', 'requirements': {'max_questions': 1}}).json()['id']
    with patch('app.api.ai.generate_questions', side_effect=[invalid, valid]) as generate:
        response = client.post(f'/api/jobs/{job_id}/generate-questions')
    assert response.status_code == 200
    assert generate.call_count == 2 and generate.call_args.args[2]
