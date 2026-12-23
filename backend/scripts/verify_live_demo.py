"""Optional live Groq verification with fictional data and an isolated database."""
import argparse
import os
from pathlib import Path
from tempfile import TemporaryDirectory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true', help='Send the fictional brief and answers to Groq')
    if not parser.parse_args().live:
        parser.error('Pass --live to run external Groq calls.')

    with TemporaryDirectory(prefix='screeniq-demo-') as directory:
        os.environ['SCREENIQ_DATABASE_URL'] = 'sqlite:///' + (Path(directory) / 'demo.db').as_posix()
        os.environ['SCREENIQ_AI_MODE'] = 'groq'
        from fastapi.testclient import TestClient
        from app.core.database import engine
        from app.main import app

        def checked(response):
            if not response.is_success:
                raise RuntimeError(f'HTTP {response.status_code}: {response.json().get("detail", "Request failed")}')
            return response.json()

        try:
            with TestClient(app) as client:
                brief = ('We need two Data Analysts at fictional Northstar Logistics in Melbourne. '
                         'Require SQL and reporting experience. Python is preferred. Ask about a data quality issue '
                         'they resolved and how they communicate findings. Keep screening to five questions.')
                job = checked(client.post('/api/briefs/analyze', json={'brief': brief}))['job']
                if job['requirements']['ambiguities']:
                    body = {k: job[k] for k in ('title', 'company', 'location', 'brief', 'requirements')}
                    body['requirements']['ambiguity_resolution'] = 'Synthetic reviewer confirms the stated requirements.'
                    job = checked(client.put(f"/api/jobs/{job['id']}", json=body))
                job = checked(client.post(f"/api/jobs/{job['id']}/generate-questions"))['job']
                checked(client.post(f"/api/jobs/{job['id']}/publish"))
                session = checked(client.post(f"/api/screenings/{job['id']}", json={'name': 'Fictional Analyst'}))

                def answer(field):
                    kind, signal = field['answer_type'], field.get('signal', 'general')
                    if kind == 'yes_no': return True
                    if kind == 'numeric': return 3000 if signal == 'salary' else 3
                    if kind == 'multiple_choice': return field['options'][0]
                    if signal == 'salary': return '3000'
                    if signal == 'language': return 'English'
                    return 'I checked duplicate records in a reporting dataset and explained the correction to operations.'

                while session['next_question']:
                    question = next(q for q in job['questions'] if q['id'] == session['next_question']['id'])
                    value = ({f['key']: answer(f) for f in question['fields']}
                             if question['answer_type'] == 'structured' else answer(question))
                    session = checked(client.post(f"/api/applications/{session['id']}/answers",
                                      json={'question_id': question['id'], 'value': value}))
                report = checked(client.post(f"/api/candidates/{session['id']}/evaluate"))['report']
                print(f"Live flow: {job['title']}, {len(job['questions'])} questions, {session['status']}, "
                      f"evaluation {report['qualitative']['provider']}")
        finally:
            engine.dispose()


if __name__ == '__main__':
    main()
