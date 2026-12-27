from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import Field
from sqlalchemy.orm import Session

from app.ai.service import extract_brief, generate_questions, metadata, validate_generated_questions
from app.core.database import get_db
from app.core.config import settings
from app.models import Job, Question
from app.schemas.screening import JobView, Requirements, Schema
from app.services.screening import get_job, require_draft, validate_question_limit, validate_questions
from app.core.limits import DEFAULT_QUESTION_COUNT

router = APIRouter(prefix="/api", tags=["AI drafting"])


class BriefInput(Schema):
    brief: str = Field(min_length=10, max_length=30000)


class DraftResult(Schema):
    provider: str
    model: str | None
    fallback_provider: str | None = None
    fallback_model: str | None = None
    job: JobView


@router.get("/ai/status")
def ai_status():
    return {**metadata(), "question_safety_max": settings.question_safety_max}


@router.post("/briefs/analyze", response_model=DraftResult, status_code=status.HTTP_201_CREATED)
def analyze_new_brief(body: BriefInput, db: Session = Depends(get_db)):
    result = extract_brief(body.brief)
    result.requirements.max_questions = DEFAULT_QUESTION_COUNT
    job = Job(**result.model_dump(), brief=body.brief)
    db.add(job)
    db.commit()
    return {**metadata(), "job": job}


@router.post("/jobs/{job_id}/analyze", response_model=DraftResult)
def analyze_existing_brief(job_id: str, db: Session = Depends(get_db)):
    job = get_job(db, job_id)
    require_draft(job)
    if len(job.brief.strip()) < 10:
        raise HTTPException(422, "Enter a hiring brief before analysis")
    result = extract_brief(job.brief)
    result.requirements.max_questions = Requirements.model_validate(job.requirements).max_questions
    for key, value in result.model_dump().items():
        setattr(job, key, value)
    job.questions = []
    db.commit()
    return {**metadata(), "job": job}


@router.post("/jobs/{job_id}/generate-questions", response_model=DraftResult)
def generate_for_job(job_id: str, db: Session = Depends(get_db)):
    job = get_job(db, job_id)
    require_draft(job)
    requirements = Requirements.model_validate(job.requirements)
    validate_question_limit(requirements)
    feedback = None
    for attempt in range(3):
        try:
            result = generate_questions(job.title, requirements, feedback, brief=job.brief)
            validate_generated_questions(result, requirements.max_questions)
            validate_questions(job, result.questions, publishing=True)
            break
        except HTTPException as exc:
            if exc.status_code != 422 or settings.ai_mode != 'groq' or attempt == 2:
                raise
            feedback = str(exc.detail)
    job.questions = [Question(position=index, **question.model_dump()) for index, question in enumerate(result.questions)]
    db.commit()
    return {**metadata(), "job": job}
