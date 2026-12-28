from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import Answer, Candidate, Job, Question, Report
from app.schemas.screening import CandidateCreate, JobCreate, JobView, QuestionInput, QuestionList, QuestionValidation, Requirements, ScreeningInfo, SessionView, SubmitAnswer
from app.services.screening import (finish_candidate, get_candidate, get_job, publish_job, require_draft, session_view, validate_question_limit,
                                    start_candidate, submit_candidate_answer, validate_questions)
from app.services.evaluation import refresh_completion, run_evaluation
from app.services.integrity import temporary_integrity
from app.rules.response_integrity import IntegrityThresholds
from app.core.config import settings
from app.services.question_coverage import question_coverage

router = APIRouter(prefix="/api", tags=["screening"])


@router.post("/jobs", response_model=JobView, status_code=status.HTTP_201_CREATED)
def create_job(body: JobCreate, db: Session = Depends(get_db)):
    validate_question_limit(body.requirements)
    job = Job(**body.model_dump())
    db.add(job)
    db.commit()
    return job


@router.get("/jobs", response_model=list[JobView])
def list_jobs(db: Session = Depends(get_db)):
    return db.scalars(select(Job).order_by(Job.created_at.desc())).all()


@router.get("/jobs/{job_id}", response_model=JobView)
def read_job(job_id: str, db: Session = Depends(get_db)):
    return get_job(db, job_id)


@router.put("/jobs/{job_id}", response_model=JobView)
def update_job(job_id: str, body: JobCreate, db: Session = Depends(get_db)):
    validate_question_limit(body.requirements)
    job = get_job(db, job_id)
    require_draft(job)
    context_changed = body.title != job.title or body.brief != job.brief
    if context_changed:
        if body.requirements.rules.banking_min_years is not None:
            raise HTTPException(422, "Remove the legacy banking exception before changing the job context. Add a sourced criterion if applicable.")
        for criterion in body.requirements.rules.criteria:
            criterion.approved = False
        rules = body.requirements.rules
        if (rules.criteria or rules.min_experience_years is not None or rules.require_rotating_shifts
                or rules.require_weekends or rules.required_language or rules.salary_ceiling is not None):
            warning = "Job context changed. Review eligibility rules against the updated brief."
            if warning not in body.requirements.ambiguities:
                body.requirements.ambiguities.append(warning)
            body.requirements.ambiguity_resolution = ""
    for key, value in body.model_dump().items():
        setattr(job, key, value)
    db.commit()
    return job


@router.put("/jobs/{job_id}/questions", response_model=JobView)
def replace_questions(job_id: str, body: QuestionList, db: Session = Depends(get_db)):
    job = get_job(db, job_id)
    require_draft(job)
    validate_questions(job, body.questions)
    job.questions = [Question(position=index, **question.model_dump()) for index, question in enumerate(body.questions)]
    db.commit()
    return job


@router.get("/jobs/{job_id}/question-validation", response_model=QuestionValidation)
def read_question_validation(job_id: str, db: Session = Depends(get_db)):
    job = get_job(db, job_id)
    requirements = Requirements.model_validate(job.requirements)
    questions = [QuestionInput.model_validate(question, from_attributes=True) for question in job.questions]
    missing = question_coverage(requirements, questions)
    return {"ready": not missing, "missing_rules": missing}


@router.post("/jobs/{job_id}/publish", response_model=JobView)
def publish(job_id: str, db: Session = Depends(get_db)):
    job = get_job(db, job_id)
    publish_job(job)
    db.commit()
    return job


@router.get("/screenings/{job_id}", response_model=ScreeningInfo)
def screening_info(job_id: str, db: Session = Depends(get_db)):
    job = get_job(db, job_id)
    if job.status != "published":
        raise HTTPException(404, "Screening not found")
    return ScreeningInfo(id=job.id, title=job.title, company=job.company,
                         location=job.location, question_count=len(job.questions))


@router.post("/screenings/{job_id}", response_model=SessionView, status_code=status.HTTP_201_CREATED)
def start_screening(job_id: str, body: CandidateCreate, db: Session = Depends(get_db)):
    job = get_job(db, job_id)
    candidate = start_candidate(db, job, body.name)
    db.commit()
    return session_view(job, candidate)


@router.get("/applications/{candidate_id}", response_model=SessionView)
def read_application(candidate_id: str, db: Session = Depends(get_db)):
    candidate = get_candidate(db, candidate_id)
    return session_view(get_job(db, candidate.job_id), candidate)


@router.post("/applications/{candidate_id}/answers", response_model=SessionView)
def submit_answer(candidate_id: str, body: SubmitAnswer, db: Session = Depends(get_db)):
    candidate = get_candidate(db, candidate_id)
    job = get_job(db, candidate.job_id)
    submit_candidate_answer(db, job, candidate, body.question_id, body.value)
    db.commit()
    temporary_integrity.record(candidate_id, body.question_id, body.activity)
    return session_view(job, candidate)


@router.post("/applications/{candidate_id}/finish", response_model=SessionView)
def finish_screening(candidate_id: str, db: Session = Depends(get_db)):
    candidate = get_candidate(db, candidate_id)
    job = get_job(db, candidate.job_id)
    finish_candidate(db, job, candidate)
    db.commit()
    return session_view(job, candidate)


def candidate_summary(candidate: Candidate, db: Session) -> dict:
    report = db.scalar(select(Report).where(Report.candidate_id == candidate.id))
    result = dict(report.result) if report else None
    if result is not None:
        ids = [item['question_id'] for item in result.get('responses', [])]
        integrity = temporary_integrity.report(candidate.id, ids, IntegrityThresholds(
            fast_seconds=settings.integrity_fast_seconds,
            large_paste_characters=settings.integrity_large_paste_characters))
        if integrity is not None:
            result['integrity'] = integrity
    return {"id": candidate.id, "name": candidate.name, "job_id": candidate.job_id,
            "status": candidate.status, "created_at": candidate.created_at,
            "submitted_at": report.created_at if report and candidate.status == "complete" else None,
            "report": result}


@router.get("/jobs/{job_id}/candidates")
def list_candidates(job_id: str, db: Session = Depends(get_db)):
    get_job(db, job_id)
    candidates = db.scalars(select(Candidate).where(Candidate.job_id == job_id)).all()
    return [candidate_summary(candidate, db) for candidate in candidates]


@router.get("/candidates/{candidate_id}")
def read_candidate(candidate_id: str, db: Session = Depends(get_db)):
    return candidate_summary(get_candidate(db, candidate_id), db)


@router.post("/candidates/{candidate_id}/check-completion")
def check_completion(candidate_id: str, db: Session = Depends(get_db)):
    candidate = get_candidate(db, candidate_id)
    if candidate.status != "complete":
        raise HTTPException(409, "Complete the screening before checking the assessment.")
    report = db.scalar(select(Report).where(Report.candidate_id == candidate_id))
    if report is None:
        raise HTTPException(404, "Assessment report not found.")
    report.result = refresh_completion(get_job(db, candidate.job_id), candidate, report)
    db.commit()
    return candidate_summary(candidate, db)


@router.post('/candidates/{candidate_id}/evaluate')
def evaluate_candidate(candidate_id: str, db: Session = Depends(get_db)):
    candidate = get_candidate(db, candidate_id)
    run_evaluation(db, get_job(db, candidate.job_id), candidate)
    return candidate_summary(candidate, db)
