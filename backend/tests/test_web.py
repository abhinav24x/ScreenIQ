import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.health import router
from app.web import mount_web


def test_combined_frontend_routes(tmp_path):
    (tmp_path / 'assets').mkdir()
    (tmp_path / 'assets' / 'app.js').write_text('console.log("test")', encoding='utf-8')
    (tmp_path / 'index.html').write_text('<html>ScreenIQ</html>', encoding='utf-8')
    app = FastAPI()
    app.include_router(router)
    mount_web(app, tmp_path)
    with TestClient(app) as client:
        assert client.get('/').text == '<html>ScreenIQ</html>'
        assert client.get('/screen/example').status_code == 200
        assert client.get('/assets/app.js').status_code == 200
        assert client.get('/api/health').json()['status'] == 'ok'


def test_missing_build_is_reported(tmp_path):
    with pytest.raises(RuntimeError, match='Frontend build not found'):
        mount_web(FastAPI(), tmp_path)
