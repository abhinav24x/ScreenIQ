from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.evaluation import evaluate_answers
from app.core.config import settings
from app.models import Candidate, Job, Report
from app.rules.completion import apply_completion_policy, completion_summary
from app.rules.screening import evaluate
from app.schemas.screening import Requirements


def apply_answer_relevance(result: dict, qualitative: dict) -> dict:
    checks = [check for check in result.get('checks', []) if check.get('rule') != 'answer_relevance']
    state = reason = None
    evidence = {}
    if qualitative.get('status') == 'pending':
        state = 'review'
        reason = 'Open-ended answers need semantic relevance evaluation before this candidate can pass.'
        evidence = {'answers_to_evaluate': qualitative.get('answer_count', 0)}
    elif qualitative.get('status') == 'complete' and qualitative.get('relevance_score') is not None:
        summary = qualitative.get('relevance_summary', {})
        score = qualitative['relevance_score']
        evidence = {'score': score, **summary}
        if summary.get('uncertain', 0):
            state = 'review'
            reason = 'Some answers could not be confidently classified for relevance.'
        elif score < 50:
            state = 'fail'
            reason = 'Most open-ended answers did not address their questions.'
        else:
            state = 'pass'
            reason = 'Open-ended answers addressed their corresponding questions.'
    if state:
        checks.append({'rule': 'answer_relevance', 'state': state, 'reason': reason, 'evidence': evidence})
    if any(check['state'] == 'fail' for check in checks):
        outcome = 'does_not_meet'
    elif not result.get('complete', False) or any(check['state'] == 'missing' for check in checks):
        outcome = 'insufficient_information'
    elif any(check['state'] == 'review' for check in checks) or not checks:
        outcome = 'needs_review'
    else:
        outcome = 'meets'
    return {**result, 'checks': checks, 'outcome': outcome}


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


def refresh_completion(job: Job, candidate: Candidate, report: Report) -> dict:
    from app.services.screening import active_questions
    answers = {a.question_id: a.value for a in candidate.answers}
    completion = completion_summary(active_questions(job, candidate), answers, settings.min_completion_percent)
    current = dict(report.result)
    if any(check["rule"] == "completion" for check in current["checks"]):
        base = evaluate(Requirements.model_validate(job.requirements), current.get("facts", {}), complete=True)
        current.update(base)
    current = apply_completion_policy(current, completion)
    qualitative = current.get("qualitative", {})
    if not completion["meets_threshold"] and qualitative.get("status") != "complete":
        current["qualitative"] = {"status": "not_applicable", "reason": "incomplete_screening", "assessments": []}
    elif completion["meets_threshold"] and qualitative.get("reason") == "incomplete_screening":
        current["qualitative"] = {"status": "pending" if open_responses(job, candidate) else "not_applicable", "assessments": []}
    qualitative = current.get('qualitative', {})
    if qualitative.get('status') == 'pending' and not qualitative.get('answer_count'):
        qualitative = {**qualitative, 'answer_count': len(open_responses(job, candidate))}
    return apply_answer_relevance(current, qualitative)


def run_evaluation(db: Session, job: Job, candidate: Candidate, provider: str | None = None, commit: bool = True) -> Report:
    if candidate.status != 'complete':
        raise HTTPException(409, 'Complete the screening before evaluating responses.')
    report = db.scalar(select(Report).where(Report.candidate_id == candidate.id))
    if report is None:
        raise HTTPException(404, 'Assessment report not found.')
    current = refresh_completion(job, candidate, report)
    completion = current["completion"]
    if not completion["meets_threshold"]:
        report.result = current
        if commit:
            db.commit()
        return report
    sources = open_responses(job, candidate)
    result = evaluate_answers(sources, provider=provider)
    result['sources'] = [{'source_id': s['source_id'], 'question': s['question']} for s in sources]
    result['evaluated_at'] = datetime.now(timezone.utc).isoformat()
    current['qualitative'] = result
    report.result = apply_answer_relevance(current, result)
    if commit:
        db.commit()
    return report
