from unittest.mock import patch

import pytest
from fastapi import HTTPException

from app.ai.evaluation import Evaluation, evaluate_answers
from app.core.config import settings
from test_screening import client


def evaluation_payload(source_index, quote='I would listen first'):
    return {'assessments': [{
        'source_index': source_index,
        'relevance': 'relevant', 'relevance_reason': 'It addresses the question with a relevant action.',
        'qualities': [{'quality': 'empathy', 'assessment': 'Listening is described.',
                       'evidence': [quote], 'support': 'supported'}],
        'strengths': [{'description': 'Starts by listening.', 'evidence': quote}],
        'concerns': [], 'missing_information': ['Escalation steps are not described.'],
        'uncertainty': 'medium', 'recommendation': 'clarify_with_candidate',
    }]}


def test_evidence_must_match(monkeypatch):
    monkeypatch.setattr(settings, 'ai_mode', 'groq')
    sources = [{'source_id': 'q1', 'question': 'How would you respond?', 'answer': 'I would listen first.'}]
    invalid = Evaluation.model_validate(evaluation_payload(0, 'Invented quote'))
    with patch('app.ai.evaluation.gemini.fallback_request_with_provider',
               return_value=(invalid, 'gemini', 'test-model')):
        with pytest.raises(HTTPException) as exc:
            evaluate_answers(sources)
    assert exc.value.status_code == 502
    valid = Evaluation.model_validate(evaluation_payload(0))
    with patch('app.ai.evaluation.gemini.fallback_request_with_provider',
               return_value=(valid, 'gemini', 'test-model')):
        result = evaluate_answers(sources)
    assert result['assessments'][0]['source_id'] == 'q1'
    assert result['assessments'][0]['qualities'][0]['evidence'] == ['I would listen first']


def test_duplicate_or_missing_sources_rejected(monkeypatch):
    monkeypatch.setattr(settings, 'ai_mode', 'groq')
    sources = [{'source_id': 'q1', 'question': 'Question', 'answer': 'I would listen first.'}]
    payload = evaluation_payload(1)
    with patch('app.ai.evaluation.gemini.fallback_request_with_provider',
               return_value=(Evaluation.model_validate(payload), 'gemini', 'test-model')):
        with pytest.raises(HTTPException) as exc:
            evaluate_answers(sources)
    assert exc.value.status_code == 502


def test_duplicate_assessment_indexes_retry_once_then_map_to_sources(monkeypatch):
    monkeypatch.setattr(settings, 'ai_mode', 'groq')
    sources = [{'source_id': 'q1', 'question': 'Question one?', 'answer': 'First answer.'},
               {'source_id': 'q2', 'question': 'Question two?', 'answer': 'Second answer.'}]
    duplicate = Evaluation.model_validate({'assessments': [
        evaluation_payload(0)['assessments'][0], evaluation_payload(0)['assessments'][0]]})
    complete = Evaluation.model_validate({'assessments': [
        evaluation_payload(0, 'First answer')['assessments'][0],
        {**evaluation_payload(0, 'Second answer')['assessments'][0], 'source_index': 1}]})
    with patch('app.ai.evaluation.gemini.fallback_request_with_provider',
               side_effect=[(duplicate, 'gemini', 'test-model'), (complete, 'gemini', 'test-model')]) as model:
        result = evaluate_answers(sources)
    assert model.call_count == 2
    assert 'validation_feedback' in model.call_args.args[1]
    assert [item['source_id'] for item in result['assessments']] == ['q1', 'q2']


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
    assert report['outcome'] == 'does_not_meet'
    assert next(c for c in report['checks'] if c['rule'] == 'weekends')['state'] == 'fail'
    assert next(c for c in report['checks'] if c['rule'] == 'answer_relevance')['state'] == 'review'
    assert report['qualitative']['provider'] == 'development'
    assert report['qualitative']['assessments'][0]['qualities'][0]['evidence'][0] in session['messages'][1]['answer']


def test_no_open_answers_needs_no_model():
    result = evaluate_answers([])
    assert result['status'] == 'not_applicable' and result['assessments'] == []


def assessed_result(sources, labels):
    points = {'relevant': 100, 'partially_relevant': 50, 'irrelevant': 0, 'uncertain': 50}
    counts = {kind: labels.count(kind) for kind in points}
    return {'provider': 'test', 'model': 'test-model', 'status': 'complete',
            'relevance_score': round(sum(points[item] for item in labels) / len(labels)),
            'relevance_summary': counts,
            'assessments': [{'source_id': source['source_id'], 'relevance': label,
                             'relevance_reason': f'Test semantic classification: {label}.',
                             'qualities': [], 'strengths': [], 'concerns': [], 'missing_information': [],
                             'uncertainty': 'low', 'recommendation': 'recruiter_review'}
                            for source, label in zip(sources, labels)]}


@pytest.mark.parametrize(('answers', 'labels', 'score', 'outcome'), [
    (['Hi'] * 5, ['irrelevant'] * 5, 0, 'does_not_meet'),
    (['asdfgh'] * 5, ['irrelevant'] * 5, 0, 'does_not_meet'),
    (['How are you?'] * 5, ['irrelevant'] * 5, 0, 'does_not_meet'),
    (['The resource was not found.'] * 5, ['relevant'] * 5, 100, 'meets'),
    (['HTTP 404 means the requested resource was not found; I would verify the URL and route.'] * 5,
     ['relevant'] * 5, 100, 'meets'),
    (['The resource was not found.'] * 2 + ['Hi'] * 3,
     ['relevant'] * 2 + ['irrelevant'] * 3, 40, 'does_not_meet'),
])
def test_semantic_relevance_changes_score_and_screening_decision(client, answers, labels, score, outcome):
    job = client.post('/api/jobs', json={'title': 'Backend Engineer'}).json()
    questions = [{'text': 'What does HTTP 404 mean?', 'answer_type': 'long_text'} for _ in answers]
    assert client.put(f"/api/jobs/{job['id']}/questions", json={'questions': questions}).status_code == 200
    assert client.post(f"/api/jobs/{job['id']}/publish").status_code == 200
    session = client.post(f"/api/screenings/{job['id']}", json={'name': 'Fictional Candidate'}).json()
    for answer in answers:
        response = client.post(f"/api/applications/{session['id']}/answers", json={
            'question_id': session['next_question']['id'], 'value': answer})
        assert response.status_code == 200, response.text
        session = response.json()
    initial = client.get(f"/api/candidates/{session['id']}").json()['report']
    assert initial['outcome'] == 'needs_review'
    assert next(c for c in initial['checks'] if c['rule'] == 'answer_relevance')['state'] == 'review'
    sources = [{'source_id': message['question_id'], 'question': message['question'], 'answer': message['answer']}
               for message in session['messages']]
    with patch('app.services.evaluation.evaluate_answers', return_value=assessed_result(sources, labels)):
        response = client.post(f"/api/candidates/{session['id']}/evaluate")
    assert response.status_code == 200, response.text
    report = response.json()['report']
    assert report['qualitative']['relevance_score'] == score
    assert report['outcome'] == outcome
    assert next(c for c in report['checks'] if c['rule'] == 'answer_relevance')['state'] == (
        'fail' if outcome == 'does_not_meet' else 'pass')
