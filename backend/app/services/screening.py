from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.ai.responsible import check_questions
from app.core.config import settings
from app.models import Answer, Candidate, Job, Question, Report
from app.rules.screening import evaluate
from app.rules.completion import apply_completion_policy, completion_summary
from app.schemas.screening import CandidateField, CandidateQuestion, FieldInput, QuestionInput, Requirements, SessionMessage, SessionView
from app.services.question_coverage import question_coverage, question_signal_answer_types


def validate_question_limit(requirements: Requirements):
    if requirements.max_questions > settings.question_safety_max:
        raise HTTPException(422, f"Question count exceeds the system safety maximum of {settings.question_safety_max}.")


def get_job(db: Session, job_id: str) -> Job:
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(404, "Job not found")
    return job


def get_candidate(db: Session, candidate_id: str) -> Candidate:
    candidate = db.get(Candidate, candidate_id)
    if candidate is None:
        raise HTTPException(404, "Application not found")
    return candidate


def require_draft(job: Job):
    if job.status != "draft":
        raise HTTPException(409, "Published flows cannot be edited")


def publish_job(job: Job):
    require_draft(job)
    requirements = Requirements.model_validate(job.requirements)
    if requirements.ambiguities and not requirements.ambiguity_resolution.strip():
        raise HTTPException(422, "Record the recruiter's interpretation of the ambiguities before publishing")
    brief = " ".join(job.brief.casefold().split())
    for criterion in requirements.rules.criteria:
        quote = " ".join(criterion.source_quote.casefold().split())
        if not quote or quote not in brief:
            raise HTTPException(422, f"Add a supporting excerpt from the hiring brief for {criterion.label}.")
    if not job.questions:
        raise HTTPException(422, "At least one question is required")
    questions = [QuestionInput.model_validate(q, from_attributes=True) for q in job.questions]
    check_questions(questions, requirements.rules.salary_ceiling)
    validate_questions(job, questions, publishing=True)
    job.status = "published"


def start_candidate(db: Session, job: Job, name: str) -> Candidate:
    if job.status != 'published':
        raise HTTPException(409, 'Screening is not published')
    candidate = Candidate(job_id=job.id, name=name)
    db.add(candidate)
    db.flush()
    return candidate


def submit_candidate_answer(db: Session, job: Job, candidate: Candidate, question_id: str, value: object):
    view = session_view(job, candidate)
    if candidate.status == 'complete' or view.next_question is None:
        raise HTTPException(409, 'Screening is already complete')
    if view.next_question.id != question_id:
        raise HTTPException(409, 'Answer the current question first')
    question = next(q for q in job.questions if q.id == question_id)
    if not valid_value(question, value):
        raise HTTPException(422, 'Answer does not match the question type')
    value = normalize_answer(question, value)
    candidate.answers.append(Answer(question_id=question.id, value=value))
    db.flush()
    if session_view(job, candidate).next_question is None:
        finish_candidate(db, job, candidate)


def finish_candidate(db: Session, job: Job, candidate: Candidate):
    if candidate.status == 'complete':
        raise HTTPException(409, 'Screening is already complete')
    candidate.status = 'complete'
    create_report(db, job, candidate)


def validate_questions(job: Job, questions: list[QuestionInput], publishing: bool = False):
    if len(questions) > Requirements.model_validate(job.requirements).max_questions:
        raise HTTPException(422, "Question count exceeds the configured limit")
    signals = set()
    types = question_signal_answer_types(Requirements.model_validate(job.requirements))
    for index, question in enumerate(questions):
        parts = question.fields if question.answer_type == "structured" else [question]
        for part in parts:
            if part.signal == "general":
                continue
            if part.signal in signals or part.signal not in types or part.answer_type not in types[part.signal]:
                raise HTTPException(422, "Screening signals must be unique and use a compatible answer type")
            signals.add(part.signal)
        if question.branch:
            parent = question.branch.question_position
            if parent >= index:
                raise HTTPException(422, "A branch must refer to an earlier question")
            if questions[parent].answer_type == "structured" or not valid_value(questions[parent], question.branch.equals):
                raise HTTPException(422, "Branch condition must match the earlier question's answer type")
    if publishing:
        rules = Requirements.model_validate(job.requirements)
        missing = question_coverage(rules, questions)
        if missing:
            details = "\n".join(f"- {item['label']}: no unconditional question assigned (signal: {item['signal']})." for item in missing)
            raise HTTPException(422, f"Question configuration incomplete:\n{details}")


def repair_generation_signal_conflicts(requirements: Requirements, questions: list[QuestionInput]) -> list[QuestionInput]:
    """Keep draft wording while dropping stale, incompatible, or duplicate signal mappings."""
    types = question_signal_answer_types(requirements)
    used: set[str] = set()
    repaired: list[QuestionInput] = []
    for question in questions:
        if question.answer_type == "structured":
            fields = []
            for field in question.fields:
                signal = field.signal
                if signal != "general" and (signal not in types or field.answer_type not in types[signal] or signal in used):
                    signal = "general"
                if signal != "general":
                    used.add(signal)
                fields.append(field.model_copy(update={"signal": signal}))
            repaired.append(question.model_copy(update={"fields": fields}))
        else:
            signal = question.signal
            if signal != "general" and (signal not in types or question.answer_type not in types[signal] or signal in used):
                signal = "general"
            if signal != "general":
                used.add(signal)
            repaired.append(question.model_copy(update={"signal": signal}))
    return repaired


def valid_value(question: QuestionInput | Question, value: object) -> bool:
    kind = question.answer_type
    if value is None or (isinstance(value, str) and not value.strip()):
        return True
    if kind == "structured":
        fields = question.fields
        keys = {field["key"] if isinstance(field, dict) else field.key for field in fields}
        if not isinstance(value, dict) or not set(value) <= keys:
            return False
        return all(valid_value(field if not isinstance(field, dict) else FieldInput.model_validate(field),
                               value.get(field["key"] if isinstance(field, dict) else field.key)) for field in fields)
    if kind == "yes_no": return isinstance(value, bool)
    if kind == "numeric": return isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0
    if kind == "multiple_choice": return isinstance(value, str) and value in question.options
    return isinstance(value, str) and bool(value.strip()) and len(value) <= 10000


def normalize_answer(question: Question, value: object):
    if question.answer_type == "structured":
        values = value if isinstance(value, dict) else {}
        return {field["key"]: normalize_scalar(values.get(field["key"])) for field in question.fields}
    return normalize_scalar(value)


def normalize_scalar(value):
    return None if value is None or (isinstance(value, str) and not value.strip()) else value


def active_questions(job: Job, candidate: Candidate) -> list[Question]:
    values = {answer.question_id: answer.value for answer in candidate.answers}
    active = []
    for question in job.questions:
        branch = question.branch
        if branch:
            parent = job.questions[branch["question_position"]]
            if parent not in active or parent.id not in values or values[parent.id] != branch["equals"]:
                continue
        active.append(question)
    return active


def session_view(job: Job, candidate: Candidate) -> SessionView:
    questions = active_questions(job, candidate)
    answered = {answer.question_id for answer in candidate.answers}
    next_question = None if candidate.status == 'complete' else next((q for q in questions if q.id not in answered), None)
    public_question = None
    if next_question:
        fields = [CandidateField(key=f["key"], label=f["label"], answer_type=f["answer_type"], options=f["options"])
                  for f in next_question.fields]
        public_question = CandidateQuestion(id=next_question.id, text=next_question.text,
                                            answer_type=next_question.answer_type, options=next_question.options, fields=fields)
    answers = {answer.question_id: answer.value for answer in candidate.answers}
    messages = [SessionMessage(question_id=q.id, question=q.text, answer=answers[q.id],
                               field_labels={f["key"]: f["label"] for f in q.fields})
                for q in job.questions if q.id in answers]
    summary = completion_summary(questions, answers, settings.min_completion_percent)
    return SessionView(id=candidate.id, job_id=job.id, job_title=job.title, status=candidate.status,
                       answered=summary["answered"], submitted=sum(q.id in answered for q in questions), total=len(questions),
                       next_question=public_question, messages=messages)


def create_report(db: Session, job: Job, candidate: Candidate):
    answers = {answer.question_id: answer.value for answer in candidate.answers}
    signals = {}
    for question in job.questions:
        if question.id not in answers:
            continue
        parts = question.fields if question.answer_type == "structured" else [{"signal": question.signal}]
        for part in parts:
            signal = part["signal"]
            if signal == "general":
                continue
            raw = answers[question.id]
            value = (raw.get(part["key"]) if isinstance(raw, dict) else None) if question.answer_type == "structured" else raw
            if signal == "salary" and isinstance(value, str):
                try:
                    from math import isfinite
                    number = float(value)
                    if isfinite(number):
                        value = number
                except ValueError:
                    pass
            signals[signal] = value
    completion = completion_summary(active_questions(job, candidate), answers, settings.min_completion_percent)
    result = apply_completion_policy(evaluate(Requirements.model_validate(job.requirements), signals, complete=True), completion)
    result['facts'] = signals
    from app.services.evaluation import apply_answer_relevance, open_responses
    sources = open_responses(job, candidate)
    result['qualitative'] = {'status': 'pending' if completion["meets_threshold"] and sources else 'not_applicable',
                             'answer_count': len(sources), 'assessments': []}
    if not completion["meets_threshold"]:
        result['qualitative']['reason'] = 'incomplete_screening'
    result = apply_answer_relevance(result, result['qualitative'])
    result["responses"] = [{"question_id": q.id, "question": q.text, "answer": answers.get(q.id)}
                           for q in active_questions(job, candidate)]
    db.add(Report(candidate_id=candidate.id, result=result))
