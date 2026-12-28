from unittest.mock import patch

from app.ai.contracts import ExtractedBrief, GeneratedQuestions
from app.core.config import settings
from app.schemas.screening import Requirements
from test_screening import client


AI_BRIEF = (
    "AI Forensic Linguist & Autonomous Agent Behaviour Auditor at Obsidian Intelligence Labs. "
    "Mandatory: Python programming, transformer architectures, RAG architectures, Bayesian inference, "
    "Unicode normalisation, and JSON tool-call trace investigation. Preferred: LangGraph, LangChain, "
    "embedding models, and vector databases."
)


def test_ai_ml_extraction_keeps_job_criteria_separate_and_drops_unsupported_banking(client, monkeypatch):
    monkeypatch.setattr(settings, "ai_mode", "groq")
    extracted = ExtractedBrief(
        title="AI Forensic Linguist & Autonomous Agent Behaviour Auditor",
        company="Obsidian Intelligence Labs", location="",
        requirements=Requirements(
            mandatory=["Python programming", "RAG architectures", "Transformer architectures"],
            preferred=["LangGraph and LangChain", "Embedding models and vector databases"],
            rules={"min_experience_years": 3, "banking_min_years": 1, "criteria": [
                {"id": "python", "label": "Python programming", "source_quote": "Python programming", "assessment": "review"},
                {"id": "rag", "label": "RAG architectures", "source_quote": "RAG architectures", "assessment": "review"},
            ]},
        ),
    )
    with patch("app.ai.service.groq.request_json", return_value=extracted):
        response = client.post("/api/briefs/analyze", json={"brief": AI_BRIEF})
    assert response.status_code == 201, response.text
    requirements = response.json()["job"]["requirements"]
    assert requirements["mandatory"] == ["Python programming", "RAG architectures", "Transformer architectures"]
    assert requirements["preferred"] == ["LangGraph and LangChain", "Embedding models and vector databases"]
    assert [item["id"] for item in requirements["rules"]["criteria"]] == ["python", "rag"]
    assert requirements["rules"]["banking_min_years"] is None
    assert requirements["rules"]["require_rotating_shifts"] is False
    assert requirements["rules"]["require_weekends"] is False
    assert requirements["rules"]["salary_ceiling"] is None
    assert not any("bank" in item.casefold() for item in requirements["ambiguities"])


def test_explicit_banking_brief_keeps_supported_legacy_exception(monkeypatch):
    monkeypatch.setattr(settings, "ai_mode", "groq")
    extracted = ExtractedBrief(title="Bank Service Officer", company="", location="", requirements=Requirements(
        rules={"min_experience_years": 2, "banking_min_years": 1}))
    with patch("app.ai.service.groq.request_json", return_value=extracted):
        from app.ai.service import extract_brief
        result = extract_brief("Need two years of customer service, or one year if the applicant has worked in banking.")
    assert result.requirements.rules.banking_min_years == 1


def test_explicit_experience_range_overrides_incorrect_zero_year_extraction(monkeypatch):
    monkeypatch.setattr(settings, "ai_mode", "groq")
    extracted = ExtractedBrief(title="AI Auditor", company="", location="",
                               requirements=Requirements(rules={"min_experience_years": 0}))
    with patch("app.ai.service.groq.request_json", return_value=extracted):
        from app.ai.service import extract_brief
        result = extract_brief("AI Auditor\nExperience: 2–5 years\nRemote")
    assert result.requirements.rules.min_experience_years == 2


def test_save_reload_and_generate_preserves_manual_unconditional_mappings(client, monkeypatch):
    monkeypatch.setattr(settings, "ai_mode", "groq")
    job = client.post("/api/jobs", json={
        "title": "AI Forensic Linguist", "brief": AI_BRIEF,
        "requirements": Requirements.model_validate({"max_questions": 5, "rules": {
            "min_experience_years": 3, "criteria": [
                {"id": "python", "label": "Python programming", "source_quote": "Python programming", "assessment": "review"},
                {"id": "rag", "label": "RAG architectures", "source_quote": "RAG architectures", "assessment": "review"},
            ]}}).model_dump(),
    }).json()
    questions = [
        {"text": "How many years of relevant experience do you have?", "answer_type": "numeric", "signal": "experience_years"},
        {"text": "Describe your Python programming experience.", "answer_type": "long_text", "signal": "criterion:python"},
    ]
    saved = client.put(f"/api/jobs/{job['id']}/questions", json={"questions": questions})
    assert saved.status_code == 200, saved.text
    reloaded = client.get(f"/api/jobs/{job['id']}").json()
    assert reloaded["questions"][0]["signal"] == "experience_years"
    assert reloaded["questions"][0]["branch"] is None
    assert reloaded["questions"][1]["signal"] == "criterion:python"
    assert reloaded["questions"][1]["branch"] is None
    validation = client.get(f"/api/jobs/{job['id']}/question-validation").json()
    assert validation["ready"] is False
    assert [(item["signal"], item["label"]) for item in validation["missing_rules"]] == [("criterion:rag", "RAG architectures")]

    questions.append({"text": "Describe your RAG architecture experience.", "answer_type": "long_text", "signal": "criterion:rag"})
    assert client.put(f"/api/jobs/{job['id']}/questions", json={"questions": questions}).status_code == 200
    validation = client.get(f"/api/jobs/{job['id']}/question-validation").json()
    assert validation == {"ready": True, "missing_rules": []}

    generated = GeneratedQuestions.model_validate({"questions": [
        {"text": "Have you evaluated an agent framework?", "answer_type": "yes_no"},
        {"text": "Describe how you evaluated it.", "answer_type": "long_text",
         "branch": {"question_position": 0, "equals": True}},
    ]})
    with patch("app.api.ai.generate_questions", return_value=generated) as generate:
        response = client.post(f"/api/jobs/{job['id']}/generate-questions", json={"questions": questions})
    assert response.status_code == 200, response.text
    assert generate.call_args.args[1].max_questions == 2
    assert [q["signal"] for q in response.json()["job"]["questions"][:3]] == [
        "experience_years", "criterion:python", "criterion:rag"]
    assert response.json()["job"]["questions"][4]["branch"]["question_position"] == 3
    assert client.get(f"/api/jobs/{job['id']}/question-validation").json()["ready"] is True


def test_conditional_question_does_not_satisfy_unconditional_rule_and_names_it(client):
    requirements = Requirements.model_validate({"max_questions": 3, "rules": {"criteria": [
        {"id": "python", "label": "Python experience", "source_quote": "Python programming", "assessment": "review"}
    ]}})
    job = client.post("/api/jobs", json={"title": "Developer", "brief": "Python programming.",
        "requirements": requirements.model_dump()}).json()
    questions = [
        {"text": "Do you have a portfolio?", "answer_type": "yes_no"},
        {"text": "Describe your Python experience.", "answer_type": "long_text", "signal": "criterion:python",
         "branch": {"question_position": 0, "equals": True}},
    ]
    assert client.put(f"/api/jobs/{job['id']}/questions", json={"questions": questions}).status_code == 200
    result = client.get(f"/api/jobs/{job['id']}/question-validation").json()
    assert result["ready"] is False
    assert result["missing_rules"][0]["label"] == "Python experience"
    publish = client.post(f"/api/jobs/{job['id']}/publish")
    assert publish.status_code == 422
    assert "Python experience: no unconditional question assigned" in publish.json()["detail"]


def test_generation_recovers_from_stale_or_duplicate_question_signals(client, monkeypatch):
    monkeypatch.setattr(settings, "ai_mode", "groq")
    requirements = Requirements.model_validate({"max_questions": 3, "rules": {"criteria": [
        {"id": "python", "label": "Python programming", "source_quote": "Python", "assessment": "review"}
    ]}})
    job = client.post("/api/jobs", json={"title": "Developer", "brief": "Python programming.",
        "requirements": requirements.model_dump()}).json()
    # The old criterion ID is structurally valid but no longer exists in these requirements.
    existing = [{"text": "Describe your Python work.", "answer_type": "long_text", "signal": "criterion:old_skill"}]
    generated = GeneratedQuestions.model_validate({"questions": [
        {"text": "Describe your Python experience.", "answer_type": "long_text", "signal": "criterion:python"},
        {"text": "Describe a recent project.", "answer_type": "long_text"},
    ]})
    with patch("app.api.ai.generate_questions", return_value=generated) as generate:
        response = client.post(f"/api/jobs/{job['id']}/generate-questions", json={"questions": existing})
    assert response.status_code == 200, response.text
    assert response.json()["job"]["questions"][0]["text"] == existing[0]["text"]
    assert response.json()["job"]["questions"][0]["signal"] == "general"
    assert "criterion:python" in {q["signal"] for q in response.json()["job"]["questions"]}
    assert generate.call_args.args[1].rules.criteria[0].id == "python"


def test_generation_drops_duplicate_mapping_but_preserves_first_valid_signal(client, monkeypatch):
    monkeypatch.setattr(settings, "ai_mode", "groq")
    requirements = Requirements.model_validate({"max_questions": 3, "rules": {
        "min_experience_years": 2,
    }})
    job = client.post("/api/jobs", json={"title": "Developer", "brief": "Two years experience.",
        "requirements": requirements.model_dump()}).json()
    existing = [
        {"text": "How many years have you worked?", "answer_type": "numeric", "signal": "experience_years"},
        {"text": "Please repeat your experience duration.", "answer_type": "numeric", "signal": "experience_years"},
    ]
    generated = GeneratedQuestions.model_validate({"questions": [
        {"text": "Describe a recent project.", "answer_type": "long_text"},
    ]})
    with patch("app.api.ai.generate_questions", return_value=generated):
        response = client.post(f"/api/jobs/{job['id']}/generate-questions", json={"questions": existing})
    assert response.status_code == 200, response.text
    signals = [q["signal"] for q in response.json()["job"]["questions"]]
    assert signals == ["experience_years", "general", "general"]


def test_generation_fills_required_signals_missed_by_the_ai_response(client, monkeypatch):
    monkeypatch.setattr(settings, "ai_mode", "groq")
    requirements = Requirements.model_validate({"max_questions": 4, "salary_requested": True, "rules": {
        "min_experience_years": 0,
        "criteria": [{"id": "json_tool_call", "label": "JSON-based tool-call trace investigation",
                      "source_quote": "JSON-based tool-call traces", "assessment": "review"}],
    }})
    job = client.post("/api/jobs", json={"title": "AI Auditor", "brief": "Experience: 2–5 years\n" + AI_BRIEF,
        "requirements": requirements.model_dump()}).json()
    existing = [{"text": "Tell us about your work.", "answer_type": "long_text"}]
    generated = GeneratedQuestions.model_validate({"questions": [
        {"text": "Tell us about a challenging project.", "answer_type": "long_text"},
        {"text": "How do you work with a team?", "answer_type": "long_text"},
        {"text": "What do you want to learn next?", "answer_type": "long_text"},
    ]})
    with patch("app.api.ai.generate_questions", return_value=generated):
        response = client.post(f"/api/jobs/{job['id']}/generate-questions", json={"questions": existing})
    assert response.status_code == 200, response.text
    questions = response.json()["job"]["questions"]
    assert response.json()["job"]["requirements"]["rules"]["min_experience_years"] == 2
    mapped = {question["signal"]: question for question in questions}
    assert mapped["experience_years"]["answer_type"] == "numeric"
    assert mapped["salary"]["answer_type"] == "short_text"
    assert mapped["criterion:json_tool_call"]["answer_type"] == "long_text"
    assert all(mapped[signal]["branch"] is None for signal in ("experience_years", "salary", "criterion:json_tool_call"))
    assert client.get(f"/api/jobs/{job['id']}/question-validation").json() == {"ready": True, "missing_rules": []}


def test_generation_groups_leftover_rules_when_all_question_slots_are_used(client, monkeypatch):
    monkeypatch.setattr(settings, "ai_mode", "groq")
    requirements = Requirements.model_validate({"max_questions": 2, "salary_requested": True, "rules": {
        "min_experience_years": 2,
        "criteria": [
            {"id": "python", "label": "Python programming", "source_quote": "Python", "assessment": "review"},
            {"id": "rag", "label": "RAG architectures", "source_quote": "RAG", "assessment": "review"},
        ],
    }})
    job = client.post("/api/jobs", json={"title": "AI Auditor", "brief": AI_BRIEF,
        "requirements": requirements.model_dump()}).json()
    generated = GeneratedQuestions.model_validate({"questions": [
        {"text": "Describe your Python experience.", "answer_type": "long_text", "signal": "criterion:python"},
        {"text": "Describe your RAG experience.", "answer_type": "long_text", "signal": "criterion:rag"},
    ]})
    with patch("app.api.ai.generate_questions", return_value=generated):
        response = client.post(f"/api/jobs/{job['id']}/generate-questions", json={"questions": []})
    assert response.status_code == 200, response.text
    questions = response.json()["job"]["questions"]
    assert len(questions) == 2
    mapped = {field["signal"] for question in questions for field in question["fields"]}
    mapped.update(question["signal"] for question in questions if question["answer_type"] != "structured")
    assert {"experience_years", "salary", "criterion:python", "criterion:rag"} <= mapped
    assert client.get(f"/api/jobs/{job['id']}/question-validation").json() == {"ready": True, "missing_rules": []}


def test_existing_banking_demo_keeps_legacy_unconditional_coverage(client):
    demo = client.post("/api/demos/larkfield")
    assert demo.status_code == 201, demo.text
    validation = client.get(f"/api/jobs/{demo.json()['job_id']}/question-validation").json()
    assert validation == {"ready": True, "missing_rules": []}
