from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import Field
from sqlalchemy.orm import Session

from app.ai.service import apply_explicit_experience_range, extract_brief, generate_questions, metadata, validate_generated_questions
from app.core.database import get_db
from app.core.config import settings
from app.models import Job, Question
from app.schemas.screening import FieldInput, JobView, QuestionInput, QuestionList, Requirements, Schema
from app.services.screening import get_job, repair_generation_signal_conflicts, require_draft, validate_question_limit, validate_questions
from app.services.question_coverage import configured_question_rules, question_coverage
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


def requirements_for_uncovered_rules(requirements: Requirements, covered_signals: set[str]) -> Requirements:
    result = requirements.model_copy(deep=True)
    rules = result.rules
    if "experience_years" in covered_signals:
        rules.min_experience_years = None
    if "banking_experience" in covered_signals and "experience_years" in covered_signals:
        rules.banking_min_years = None
    elif "banking_experience" in covered_signals and rules.banking_min_years is not None:
        bank_threshold = rules.banking_min_years
        rules.banking_min_years = None
        if rules.min_experience_years is None:
            rules.min_experience_years = bank_threshold
    if "rotating_shifts" in covered_signals:
        rules.require_rotating_shifts = False
    if "weekends" in covered_signals:
        rules.require_weekends = False
    if "salary" in covered_signals:
        result.salary_requested = False
        rules.salary_ceiling = None
    if "language" in covered_signals:
        rules.required_language = None
    rules.criteria = [criterion for criterion in rules.criteria if f"criterion:{criterion.id}" not in covered_signals]
    return result


def question_for_rule(signal: str, label: str, answer_type: str) -> QuestionInput:
    if signal == "experience_years":
        text = "How many years of relevant professional experience do you have?"
    elif signal == "banking_experience":
        text = "Do you have professional experience in banking?"
    elif signal == "rotating_shifts":
        text = "Can you work rotating shifts?"
    elif signal == "weekends":
        text = "Can you work weekends when scheduled?"
    elif signal == "salary":
        text = "What are your salary expectations?"
    elif signal == "language":
        language = label.removeprefix("Required language: ")
        text = f"Which languages can you use professionally, including {language}?"
    elif answer_type == "yes_no":
        text = f"Do you have experience with {label}?"
    elif answer_type == "numeric":
        text = f"How many years of experience do you have with {label}?"
    else:
        text = f"Describe your experience with {label}. Give one concrete example and explain your contribution."
    return QuestionInput(text=text, answer_type=answer_type, signal=signal)


def fill_missing_rule_questions(requirements: Requirements, existing_count: int,
                                questions: list[QuestionInput]) -> list[QuestionInput]:
    """Replace generated questions that missed a required signal with safe mapped prompts."""
    gaps = question_coverage(requirements, questions)
    missing = {item["signal"] for item in gaps}
    if not missing:
        return questions
    configured = set(configured_question_rules(requirements))
    already_covered = configured - missing
    used_indexes: set[int] = set()
    for gap in gaps:
        candidate = None
        for index in range(existing_count, len(questions)):
            if index in used_indexes:
                continue
            question = questions[index]
            signals = ({field.signal for field in question.fields} if question.answer_type == "structured"
                       else {question.signal})
            if not signals.intersection(already_covered):
                candidate = index
                break
        if candidate is None:
            remaining = [item for item in gaps
                         if item["signal"] in {gap_item["signal"] for gap_item in question_coverage(requirements, questions)}]
            for index in range(existing_count, len(questions)):
                if index in used_indexes:
                    continue
                question = questions[index]
                if question.answer_type == "structured":
                    fields = list(question.fields)
                else:
                    fields = []
                    if question.signal != "general":
                        fields.append(FieldInput(key="screening_1", label=question.text[:500],
                                                 answer_type=question.answer_type, signal=question.signal,
                                                 options=question.options))
                    elif question.text.strip():
                        fields.append(FieldInput(key="screening_1", label=question.text[:500],
                                                 answer_type="long_text", signal="general"))
                present = {field.signal for field in fields if field.signal != "general"}
                field_keys = {field.key for field in fields}
                for item in remaining:
                    if item["signal"] in present:
                        continue
                    if len(fields) >= 8:
                        break
                    prompt = question_for_rule(item["signal"], item["label"], item["answer_type"])
                    field_number = len(fields) + 1
                    key = f"screening_{field_number}"
                    while key in field_keys:
                        field_number += 1
                        key = f"screening_{field_number}"
                    fields.append(FieldInput(key=key, label=prompt.text,
                                             answer_type=item["answer_type"], signal=item["signal"],
                                             options=prompt.options))
                    field_keys.add(key)
                if len(fields) >= 2 and len({field.key for field in fields}) == len(fields):
                    questions[index] = QuestionInput(text=question.text, answer_type="structured", fields=fields)
                    used_indexes.add(index)
                    break
            continue
        questions[candidate] = question_for_rule(gap["signal"], gap["label"], gap["answer_type"])
        used_indexes.add(candidate)
    return questions


@router.post("/jobs/{job_id}/generate-questions", response_model=DraftResult)
def generate_for_job(job_id: str, body: QuestionList | None = None, db: Session = Depends(get_db)):
    job = get_job(db, job_id)
    require_draft(job)
    requirements = Requirements.model_validate(job.requirements)
    validate_question_limit(requirements)
    apply_explicit_experience_range(requirements, job.brief)
    existing = body.questions if body is not None else [QuestionInput.model_validate(question, from_attributes=True) for question in job.questions]
    if len(existing) > requirements.max_questions:
        raise HTTPException(422, "Existing questions exceed the configured question limit.")
    existing = repair_generation_signal_conflicts(requirements, existing)
    validate_questions(job, existing)
    gaps = question_coverage(requirements, existing)
    required_signals = set(configured_question_rules(requirements))
    covered_signals = required_signals - {item["signal"] for item in gaps}
    remaining_count = requirements.max_questions - len(existing)
    if remaining_count == 0:
        validate_questions(job, existing, publishing=True)
        job.requirements = requirements.model_dump()
        job.questions = [Question(position=index, **question.model_dump()) for index, question in enumerate(existing)]
        db.commit()
        return {**metadata(), "job": job}
    generation_requirements = requirements_for_uncovered_rules(requirements, covered_signals)
    generation_requirements.max_questions = remaining_count
    feedback = None
    combined = None
    for attempt in range(3):
        try:
            result = generate_questions(job.title, generation_requirements, feedback, brief=job.brief)
            validate_generated_questions(result, remaining_count)
            generated = []
            for question in result.questions:
                if question.branch is not None:
                    question = question.model_copy(update={"branch": question.branch.model_copy(
                        update={"question_position": question.branch.question_position + len(existing)})})
                generated.append(question)
            combined = [*existing, *generated]
            validate_questions(job, combined)
            combined = fill_missing_rule_questions(requirements, len(existing), combined)
            validate_questions(job, combined, publishing=True)
            break
        except HTTPException as exc:
            if exc.status_code != 422 or settings.ai_mode != 'groq' or attempt == 2:
                raise
            feedback = str(exc.detail)
    if combined is None:
        raise HTTPException(422, "Question generation did not produce a valid configuration.")
    job.requirements = requirements.model_dump()
    job.questions = [Question(position=index, **question.model_dump()) for index, question in enumerate(combined)]
    db.commit()
    return {**metadata(), "job": job}
