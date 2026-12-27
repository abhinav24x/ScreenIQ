from unittest.mock import patch

from test_screening import client


def test_demo_runs_real_pipeline_without_external_calls(client):
    with patch('app.ai.groq.request_json', side_effect=AssertionError('Demo must stay local')):
        response = client.post('/api/demos/larkfield')
    assert response.status_code == 201, response.text
    demo = response.json()
    assert demo['evaluation_provider'] == 'development'
    job = client.get(f"/api/jobs/{demo['job_id']}").json()
    assert job['status'] == 'published' and len(job['questions']) == 5
    assert job['requirements']['ambiguity_resolution']
    assert job['requirements']['inappropriate_criteria']
    assert [c['outcome'] for c in demo['candidates']] == ['needs_review', 'does_not_meet', 'needs_review']
    for candidate in demo['candidates']:
        report = client.get(f"/api/candidates/{candidate['id']}").json()['report']
        assert len(report['responses']) == 5
        assert report['qualitative']['provider'] == 'development'
    awkward = client.get(f"/api/candidates/{demo['candidates'][2]['id']}").json()['report']
    assert next(c for c in awkward['checks'] if c['rule'] == 'experience')['state'] == 'pass'
    assert next(c for c in awkward['checks'] if c['rule'] == 'salary')['state'] == 'review'
