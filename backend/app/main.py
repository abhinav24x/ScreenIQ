from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.api.health import router as health_router
from app.api.ai import router as ai_router
from app.api.demo import router as demo_router
from app.api.jobs import router as jobs_router
from app.core.config import settings
from app.core.database import initialize_database
from app.web import mount_web
import app.models  # Register database models before creating tables.

@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database()
    yield


app = FastAPI(title=f"{settings.app_name} API", version="0.2.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
)
app.include_router(health_router)
app.include_router(jobs_router)
app.include_router(ai_router)
app.include_router(demo_router)

if settings.web_dist:
    mount_web(app, settings.web_dist)
