from unittest.mock import patch

import pytest
from fastapi import HTTPException

from app.ai.evaluation import Evaluation, evaluate_answers
from app.core.config import settings
from test_screening import client


def evaluation_payload(source_id, quote='I would listen first'):
    return {'assessments': [{
        'source_id': source_id,
        'qualities': [{'quality': 'empathy', 'assessment': 'Listening is described.',
                       'evidence': [quote], 'support': 'supported'}],
        'strengths': [{'description': 'Starts by listening.', 'evidence': quote}],
        'concerns': [], 'missing_information': ['Escalation steps are not described.'],
        'uncertainty': 'medium', 'recommendation': 'clarify_with_candidate',
    }]}


def test_evidence_must_match(monkeypatch):
    monkeypatch.setattr(settings, 'ai_mode', 'groq')
    sources = [{'source_id': 'q1', 'question': 'How would you respond?', 'answer': 'I would listen first.'}]
    with patch('app.ai.evaluation.groq.request_json', return_value=Evaluation.model_validate(evaluation_payload('q1', 'Invented quote'))):
        with pytest.raises(HTTPException) as exc:
            evaluate_answers(sources)
    assert exc.value.status_code == 502
    with patch('app.ai.evaluation.groq.request_json', return_value=Evaluation.model_validate(evaluation_payload('q1'))):
        assert evaluate_answers(sources)['assessments'][0]['qualities'][0]['evidence'] == ['I would listen first']


def test_duplicate_or_missing_sources_rejected(monkeypatch):
    monkeypatch.setattr(settings, 'ai_mode', 'groq')
    sources = [{'source_id': 'q1', 'question': 'Question', 'answer': 'I would listen first.'}]
    payload = evaluation_payload('q2')
    with patch('app.ai.evaluation.groq.request_json', return_value=Evaluation.model_validate(payload)):
        with pytest.raises(HTTPException) as exc:
            evaluate_answers(sources)
    assert exc.value.status_code == 502


def test_evaluation_pipeline_preserves_failed_rule(client, monkeypatch):
    monkeypatch.setattr(settings, 'ai_mode', 'development')
    job = client.post('/api/jobs', json={'title': 'Service Officer', 'requirements': {
        'rules': {'require_weekends': True}}}).json()
    questions = [{'text': 'Can you work weekends?', 'answer_type': 'yes_no', 'signal': 'weekends'},
                 {'text': 'How would you handle a complaint?', 'answer_type': 'long_text'}]
    assert client.put(f"/api/jobs/{job['id']}/questions", json={'questions': questions}).status_code == 200
    assert client.post(f"/api/jobs/{job['id']}/publish").status_code == 200
    session = client.post(f"/api/screenings/{job['id']}", json={'name': 'Fictional Candidate'}).json()
    cid = session['id']
    assert client.post(f'/api/candidates/{cid}/evaluate').status_code == 409
    for value in [False, 'I would listen first and explain the next steps.']:
        response = client.post(f'/api/applications/{cid}/answers', json={'question_id': session['next_question']['id'], 'value': value})
        assert response.status_code == 200
        session = response.json()
    before = client.get(f'/api/candidates/{cid}').json()['report']
    assert before['qualitative']['status'] == 'pending'
    response = client.post(f'/api/candidates/{cid}/evaluate')
    assert response.status_code == 200, response.text
    report = response.json()['report']
    assert report['outcome'] == 'does_not_meet' and report['checks'] == before['checks']
    assert report['qualitative']['provider'] == 'development'
    assert report['qualitative']['assessments'][0]['qualities'][0]['evidence'][0] in session['messages'][1]['answer']


def test_no_open_answers_needs_no_model():
    result = evaluate_answers([])
    assert result['status'] == 'not_applicable' and result['assessments'] == []
