from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.evaluation import evaluate_answers
from app.models import Candidate, Job, Report


def open_responses(job: Job, candidate: Candidate) -> list[dict]:
    answers = {a.question_id: a.value for a in candidate.answers}
    review_signals = {f"criterion:{c['id']}" for c in job.requirements.get("rules", {}).get("criteria", [])
                      if c.get("assessment", "review") == "review"}
    open_signals = {"general", *review_signals}
    sources = []
    for question in job.questions:
        if question.id not in answers:
            continue
        answer = answers[question.id]
        if question.answer_type == 'structured':
            for field in question.fields:
                value = answer.get(field['key']) if isinstance(answer, dict) else None
                if field['signal'] in open_signals and field['answer_type'] in ('short_text', 'long_text') and isinstance(value, str) and value.strip():
                    sources.append({'source_id': f"{question.id}:{field['key']}", 'question': f"{question.text} — {field['label']}", 'answer': value})
        elif question.signal in open_signals and question.answer_type in ('short_text', 'long_text') and isinstance(answer, str) and answer.strip():
            sources.append({'source_id': question.id, 'question': question.text, 'answer': answer})
    return sources


def run_evaluation(db: Session, job: Job, candidate: Candidate, provider: str | None = None, commit: bool = True) -> Report:
    if candidate.status != 'complete':
        raise HTTPException(409, 'Complete the screening before evaluating responses.')
    report = db.scalar(select(Report).where(Report.candidate_id == candidate.id))
    if report is None:
        raise HTTPException(404, 'Assessment report not found.')
    sources = open_responses(job, candidate)
    result = evaluate_answers(sources, provider=provider)
    result['sources'] = [{'source_id': s['source_id'], 'question': s['question']} for s in sources]
    result['evaluated_at'] = datetime.now(timezone.utc).isoformat()
    report.result = {**report.result, 'qualitative': result}
    if commit:
        db.commit()
    return report
