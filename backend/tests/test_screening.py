import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.core.database import Base, get_db, make_engine
from app.main import app
from app.rules.screening import evaluate
from app.schemas.screening import Requirements


@pytest.fixture
def client(tmp_path):
    engine = make_engine(f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)

    def override_db():
        with sessions() as db:
            yield db

    app.dependency_overrides[get_db] = override_db
    yield TestClient(app)
    app.dependency_overrides.clear()
    engine.dispose()


def requirements():
    return Requirements.model_validate({"salary_requested": True, "rules": {
        "require_rotating_shifts": True, "require_weekends": True,
        "min_experience_years": 2, "banking_min_years": 1,
        "allow_freshers": None, "salary_ceiling": 3200,
    }})


def test_rules():
    rules = requirements()
    base = {"experience_years": 2, "rotating_shifts": True, "weekends": True, "salary": 3000}
    assert evaluate(rules, base, True)["outcome"] == "meets"
    assert evaluate(rules, {**base, "weekends": False}, True)["outcome"] == "does_not_meet"
    exception = evaluate(rules, {**base, "experience_years": 1, "banking_experience": True, "salary": "negotiable"}, True)
    assert exception["outcome"] == "needs_review"
    assert next(c for c in exception["checks"] if c["rule"] == "experience")["state"] == "pass"
    assert evaluate(rules, {**base, "experience_years": 0}, True)["outcome"] == "needs_review"
    assert evaluate(rules, base, False)["outcome"] == "insufficient_information"


def test_complete_screening(client):
    job = client.post("/api/jobs", json={"title": "Service Officer", "requirements": requirements().model_dump()}).json()
    assert job["is_demo"] is False
    job_id = job["id"]
    assert client.post(f"/api/screenings/{job_id}", json={"name": "Fictional A"}).status_code == 409
    questions = [
        {"text": "Years of service?", "answer_type": "numeric", "signal": "experience_years"},
        {"text": "Bank experience?", "answer_type": "yes_no", "signal": "banking_experience"},
        {"text": "Rotating shifts?", "answer_type": "yes_no", "signal": "rotating_shifts"},
        {"text": "Weekends?", "answer_type": "yes_no", "signal": "weekends"},
        {"text": "Monthly salary expectation?", "answer_type": "short_text", "signal": "salary"},
    ]
    assert client.put(f"/api/jobs/{job_id}/questions", json={"questions": questions}).status_code == 200
    assert client.post(f"/api/jobs/{job_id}/publish").status_code == 200
    assert client.put(f"/api/jobs/{job_id}/questions", json={"questions": questions}).status_code == 409
    session = client.post(f"/api/screenings/{job_id}", json={"name": "Fictional C"}).json()
    candidate_id = session["id"]
    for value in [1, True, True, True, "Negotiable"]:
        question = session["next_question"]
        assert "signal" not in question and "requirements" not in session
        response = client.post(f"/api/applications/{candidate_id}/answers", json={"question_id": question["id"], "value": value})
        assert response.status_code == 200, response.text
        session = response.json()
    assert session["status"] == "complete"
    report = client.get(f"/api/candidates/{candidate_id}").json()["report"]
    assert report["outcome"] == "needs_review"
    assert len(report["responses"]) == 5
    assert client.post(f"/api/applications/{candidate_id}/answers", json={"question_id": question["id"], "value": "3000"}).status_code == 409


def test_branch_and_limits(client):
    job_id = client.post("/api/jobs", json={"title": "Designer"}).json()["id"]
    questions = [
        {"text": "Have portfolio?", "answer_type": "yes_no"},
        {"text": "Describe portfolio", "answer_type": "long_text", "branch": {"question_position": 0, "equals": True}},
        {"text": "Describe your interests", "answer_type": "short_text"},
    ]
    assert client.put(f"/api/jobs/{job_id}/questions", json={"questions": questions * 2}).status_code == 422
    assert client.put(f"/api/jobs/{job_id}/questions", json={"questions": questions}).status_code == 200
    assert client.post(f"/api/jobs/{job_id}/publish").status_code == 200
    session = client.post(f"/api/screenings/{job_id}", json={"name": "Fictional D"}).json()
    response = client.post(f"/api/applications/{session['id']}/answers", json={"question_id": session["next_question"]["id"], "value": False})
    assert response.json()["next_question"]["text"] == "Describe your interests"


def test_clear_draft_questions(client):
    job_id = client.post("/api/jobs", json={"title": "Designer"}).json()["id"]
    assert client.put(f"/api/jobs/{job_id}/questions", json={"questions": [
        {"text": "Describe your work", "answer_type": "long_text"}]}).status_code == 200
    response = client.put(f"/api/jobs/{job_id}/questions", json={"questions": []})
    assert response.status_code == 200 and response.json()["questions"] == []
    assert client.post(f"/api/jobs/{job_id}/publish").status_code == 422


def test_candidate_link_and_resume(client):
    job_id = client.post("/api/jobs", json={"title": "Research Assistant", "company": "Fictional Lab", "location": "Perth"}).json()["id"]
    assert client.get(f"/api/screenings/{job_id}").status_code == 404
    questions = [{"text": "Have you worked in a lab?", "answer_type": "yes_no"},
                 {"text": "Describe your research interests.", "answer_type": "long_text"}]
    assert client.put(f"/api/jobs/{job_id}/questions", json={"questions": questions}).status_code == 200
    assert client.post(f"/api/jobs/{job_id}/publish").status_code == 200
    info = client.get(f"/api/screenings/{job_id}").json()
    assert info == {"id": job_id, "title": "Research Assistant", "company": "Fictional Lab", "location": "Perth", "question_count": 2}
    session = client.post(f"/api/screenings/{job_id}", json={"name": "Fictional Candidate"}).json()
    assert session["job_id"] == job_id and session["messages"] == []
    response = client.post(f"/api/applications/{session['id']}/answers", json={"question_id": session["next_question"]["id"], "value": True})
    assert response.status_code == 200
    resumed = client.get(f"/api/applications/{session['id']}").json()
    assert resumed["answered"] == 1 and resumed["messages"][0]["answer"] is True
    assert resumed["next_question"]["text"] == "Describe your research interests."
    complete = client.post(f"/api/applications/{session['id']}/answers", json={"question_id": resumed["next_question"]["id"], "value": "Marine ecology"}).json()
    assert complete["status"] == "complete" and complete["next_question"] is None
    assert len(complete["messages"]) == 2


@pytest.mark.parametrize(("name", "values", "outcome"), [
    ("Candidate A", [2, False, True, True, 3000], "meets"),
    ("Candidate B", [3, False, True, False, 3000], "does_not_meet"),
    ("Candidate C", [1, True, True, True, "Negotiable"], "needs_review"),
])
def test_demo_outcomes(client, name, values, outcome):
    job_id = client.post("/api/jobs", json={"title": "Service Officer", "requirements": requirements().model_dump()}).json()["id"]
    questions = [
        {"text": "Years?", "answer_type": "numeric", "signal": "experience_years"},
        {"text": "Bank experience?", "answer_type": "yes_no", "signal": "banking_experience"},
        {"text": "Rotating shifts?", "answer_type": "yes_no", "signal": "rotating_shifts"},
        {"text": "Weekends?", "answer_type": "yes_no", "signal": "weekends"},
        {"text": "Salary?", "answer_type": "short_text", "signal": "salary"},
    ]
    assert client.put(f"/api/jobs/{job_id}/questions", json={"questions": questions}).status_code == 200
    assert client.post(f"/api/jobs/{job_id}/publish").status_code == 200
    session = client.post(f"/api/screenings/{job_id}", json={"name": name}).json()
    for value in values:
        response = client.post(f"/api/applications/{session['id']}/answers", json={
            "question_id": session["next_question"]["id"], "value": str(value) if isinstance(value, int) and not isinstance(value, bool) and value == 3000 else value,
        })
        assert response.status_code == 200, response.text
        session = response.json()
    report = client.get(f"/api/candidates/{session['id']}").json()["report"]
    assert report["outcome"] == outcome


def test_fresher_policy_and_required_inputs():
    rules = requirements().model_dump()
    rules["rules"]["allow_freshers"] = True
    signals = {"experience_years": 0, "rotating_shifts": True, "weekends": True, "salary": 3000}
    assert evaluate(Requirements.model_validate(rules), signals, True)["outcome"] == "meets"
    assert evaluate(Requirements.model_validate(rules), {**signals, "weekends": None}, True)["outcome"] == "insufficient_information"


def test_grouped_fields(client):
    job_id = client.post("/api/jobs", json={"title": "Service Officer", "requirements": requirements().model_dump()}).json()["id"]
    questions = [
        {"text": "Tell us about your experience", "answer_type": "structured", "fields": [
            {"key": "years", "label": "Years of service", "answer_type": "numeric", "signal": "experience_years"},
            {"key": "bank", "label": "Worked in banking?", "answer_type": "yes_no", "signal": "banking_experience"}]},
        {"text": "Confirm availability", "answer_type": "structured", "fields": [
            {"key": "shifts", "label": "Rotating shifts?", "answer_type": "yes_no", "signal": "rotating_shifts"},
            {"key": "weekends", "label": "Weekends?", "answer_type": "yes_no", "signal": "weekends"}]},
        {"text": "Salary expectation?", "answer_type": "numeric", "signal": "salary"},
    ]
    assert client.put(f"/api/jobs/{job_id}/questions", json={"questions": questions}).status_code == 200
    assert client.post(f"/api/jobs/{job_id}/publish").status_code == 200
    session = client.post(f"/api/screenings/{job_id}", json={"name": "Fictional C"}).json()
    for value in [{"years": 1, "bank": True}, {"shifts": True, "weekends": True}, 3000]:
        response = client.post(f"/api/applications/{session['id']}/answers", json={"question_id": session["next_question"]["id"], "value": value})
        assert response.status_code == 200, response.text
        session = response.json()
    assert client.get(f"/api/candidates/{session['id']}").json()["report"]["outcome"] == "meets"
