from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.core.database import Base, get_db, make_engine
from app.main import app
from app.rules.response_integrity import IntegrityThresholds
from app.schemas.screening import AnswerActivity
from app.services.integrity import TemporaryIntegrity


def test_temporary_activity_and_missing_information():
    store = TemporaryIntegrity()
    now = datetime.now(timezone.utc)
    store.record('a', '1', AnswerActivity(paste_count=2, largest_paste_characters=500,
                                         displayed_at=now, submitted_at=now + timedelta(seconds=2)))
    report = store.report('a', ['1', '2'], IntegrityThresholds())
    assert report['label'] == 'Review recommended'
    assert report['total_paste_events'] == 2
    assert 'missing_timing' in {f['code'] for f in report['questions'][1]['flags']}
    assert store.report('other', ['1'], IntegrityThresholds()) is None


def test_expired_activity_is_unavailable():
    store = TemporaryIntegrity(ttl_seconds=0)
    store.record('a', '1', None)
    assert store.report('a', ['1'], IntegrityThresholds()) is None


def test_screening_outcome_independent_of_activity(tmp_path):
    engine = make_engine(f"sqlite:///{(tmp_path / 'integrity.db').as_posix()}")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)

    def override():
        with sessions() as db:
            yield db

    app.dependency_overrides[get_db] = override
    try:
        with TestClient(app) as client:
            job = client.post('/api/jobs', json={'title': 'Developer'}).json()
            path = f"/api/jobs/{job['id']}"
            assert client.put(path + '/questions', json={'questions': [
                {'text': 'Describe a project', 'answer_type': 'long_text'}]}).status_code == 200
            assert client.post(path + '/publish').status_code == 200
            outcomes = []
            for count in (0, 3):
                session = client.post(f"/api/screenings/{job['id']}", json={'name': 'Example'}).json()
                qid = session['next_question']['id']
                now = datetime.now(timezone.utc)
                activity = {'paste_count': count, 'largest_paste_characters': 500 if count else None,
                            'displayed_at': now.isoformat(), 'submitted_at': (now + timedelta(seconds=30)).isoformat()}
                response = client.post(f"/api/applications/{session['id']}/answers",
                                       json={'question_id': qid, 'value': 'A project', 'activity': activity})
                assert response.status_code == 200
                report = client.get(f"/api/candidates/{session['id']}").json()['report']
                assert report['integrity']['total_paste_events'] == count
                outcomes.append((report['outcome'], report['checks'], report['completion']))
            assert outcomes[0] == outcomes[1]
    finally:
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()
