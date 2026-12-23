from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles


def mount_web(app: FastAPI, directory: Path) -> None:
    """Serve a built frontend when running the combined application."""
    root = directory.resolve()
    if not (root / 'index.html').is_file() or not (root / 'assets').is_dir():
        raise RuntimeError(f'Frontend build not found at {root}. Run npm run build first.')

    app.mount('/assets', StaticFiles(directory=root / 'assets'), name='frontend-assets')

    @app.get('/', include_in_schema=False)
    @app.get('/screen/{screening_id}', include_in_schema=False)
    def frontend_page(screening_id: str | None = None):
        return FileResponse(root / 'index.html')
