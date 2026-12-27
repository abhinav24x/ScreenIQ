import pytest
from unittest.mock import patch

from app.ai.development import generate
from app.ai.contracts import ExtractedBrief
from app.ai.service import extract_brief
from app.core.config import settings
from app.rules.screening import evaluate
from app.schemas.screening import Requirements
from test_screening import client


def python_requirements():
    return Requirements.model_validate({"rules": {"criteria": [
        {"id": "python", "label": "Python development", "source_quote": "Build Python APIs",
         "assessment": "confirmation", "approved": True},
        {"id": "communication", "label": "Communication", "source_quote": "Explain technical work clearly",
         "assessment": "review"},
    ]}})


def test_only_configured_approved_criteria_affect_outcome():
    requirements = python_requirements()
    assert evaluate(requirements, {"criterion:python": True, "criterion:communication": "Example",
                                   "banking_experience": False}, True)["outcome"] == "needs_review"
    assert evaluate(requirements, {"criterion:python": None, "criterion:communication": "Example"}, True)["outcome"] == "insufficient_information"
    assert evaluate(requirements, {"criterion:python": False, "criterion:communication": "Example"}, True)["outcome"] == "does_not_meet"
    requirements.rules.criteria[0].approved = False
    assert evaluate(requirements, {"criterion:python": False, "criterion:communication": "Example"}, True)["outcome"] == "needs_review"


def test_dynamic_thresholds_and_unknown_values():
    requirements = Requirements.model_validate({"rules": {"criteria": [
        {"id": "reconciliation", "label": "Reconciliation", "source_quote": "Two years of reconciliation",
         "assessment": "minimum_years", "minimum_years": 2, "approved": True}
    ]}})
    assert evaluate(requirements, {"criterion:reconciliation": 2}, True)["outcome"] == "meets"
    assert evaluate(requirements, {"criterion:reconciliation": 1}, True)["outcome"] == "does_not_meet"
    assert evaluate(requirements, {"criterion:reconciliation": "unknown"}, True)["outcome"] == "needs_review"
    assert evaluate(requirements, {"criterion:reconciliation": None}, True)["outcome"] == "insufficient_information"


def test_dynamic_screening_and_unknown_response(client):
    requirements = python_requirements()
    job = client.post("/api/jobs", json={"title": "Junior Python Developer",
        "brief": "Build Python APIs. Explain technical work clearly.",
        "requirements": requirements.model_dump()}).json()
    questions = [q.model_dump() for q in generate(requirements, job["title"]).questions]
    assert client.put(f"/api/jobs/{job['id']}/questions", json={"questions": questions}).status_code == 200
    assert client.post(f"/api/jobs/{job['id']}/publish").status_code == 200
    session = client.post(f"/api/screenings/{job['id']}", json={"name": "Fictional"}).json()
    while session["next_question"]:
        q = session["next_question"]
        value = {field["key"]: None for field in q["fields"]} if q["answer_type"] == "structured" else None
        response = client.post(f"/api/applications/{session['id']}/answers", json={"question_id": q["id"], "value": value})
        assert response.status_code == 200, response.text
        session = response.json()
    report = client.get(f"/api/candidates/{session['id']}").json()["report"]
    assert report["outcome"] == "does_not_meet"
    assert report["completion"]["answered"] == 0
    assert all(check["state"] == "missing" for check in report["checks"] if check["rule"] != "completion")


def test_publish_requires_source_and_configured_signals(client):
    requirements = python_requirements()
    job = client.post("/api/jobs", json={"title": "Developer", "brief": "Build Python APIs.",
                                        "requirements": requirements.model_dump()}).json()
    questions = [q.model_dump() for q in generate(requirements).questions]
    assert client.put(f"/api/jobs/{job['id']}/questions", json={"questions": questions}).status_code == 200
    assert client.post(f"/api/jobs/{job['id']}/publish").status_code == 422
    job = client.post("/api/jobs", json={"title": "Developer",
        "brief": "Build Python APIs. Explain technical work clearly.",
        "requirements": requirements.model_dump()}).json()
    bad = [{"text": "Unrelated", "answer_type": "yes_no", "signal": "criterion:unknown"}]
    assert client.put(f"/api/jobs/{job['id']}/questions", json={"questions": bad}).status_code == 422
    assert client.put(f"/api/jobs/{job['id']}/questions", json={"questions": [
        {"text": "Describe your work", "answer_type": "long_text"}]}).status_code == 200
    assert client.post(f"/api/jobs/{job['id']}/publish").status_code == 422


def test_context_change_invalidates_approval(client):
    requirements = python_requirements()
    body = {"title": "Developer", "brief": "Build Python APIs. Explain technical work clearly.",
            "requirements": requirements.model_dump()}
    job = client.post("/api/jobs", json=body).json()
    body["title"] = "Updated developer"
    response = client.put(f"/api/jobs/{job['id']}", json=body)
    assert response.status_code == 200
    assert response.json()["requirements"]["rules"]["criteria"][0]["approved"] is False
    assert response.json()["requirements"]["ambiguity_resolution"] == ""


def test_invalid_criteria_rejected():
    with pytest.raises(ValueError):
        Requirements.model_validate({"rules": {"criteria": [
            {"id": "skill", "label": "Skill"}, {"id": "skill", "label": "Duplicate"}]}})
    with pytest.raises(ValueError):
        Requirements.model_validate({"rules": {"criteria": [
            {"id": "skill", "label": "Skill", "assessment": "minimum_years"}]}})


def test_extracted_criteria_require_recruiter_approval(monkeypatch):
    monkeypatch.setattr(settings, "ai_mode", "groq")
    extracted = ExtractedBrief(title="Developer", company="", location="", requirements=python_requirements())
    with patch("app.ai.service.groq.request_json", return_value=extracted):
        result = extract_brief("Build Python APIs. Explain technical work clearly.")
    assert result.requirements.rules.banking_min_years is None
    assert not any(c.approved for c in result.requirements.rules.criteria)


def test_legacy_exception_cannot_follow_a_changed_job(client):
    job = client.post("/api/jobs", json={"title": "Service officer", "brief": "Banking role",
        "requirements": {"rules": {"banking_min_years": 1}}}).json()
    body = {"title": "Developer", "brief": "Build Python APIs.", "requirements": job["requirements"]}
    assert client.put(f"/api/jobs/{job['id']}", json=body).status_code == 422
    body["requirements"]["rules"]["banking_min_years"] = None
    assert client.put(f"/api/jobs/{job['id']}", json=body).status_code == 200
