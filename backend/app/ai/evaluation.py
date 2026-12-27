from typing import Literal

from fastapi import HTTPException
from pydantic import Field

from app.ai import gemini, groq
from app.ai.prompts import EVALUATION_PROMPT
from app.core.config import settings
from app.schemas.screening import Schema

Quality = Literal['empathy', 'communication', 'problem_solving', 'customer_service', 'escalation_judgement',
                  'collaboration', 'technical_reasoning', 'domain_knowledge', 'motivation', 'adaptability']


class QualityAssessment(Schema):
    quality: Quality
    assessment: str = Field(min_length=1, max_length=1000)
    evidence: list[str] = Field(max_length=3)
    support: Literal['supported', 'limited', 'unclear']


class Finding(Schema):
    description: str = Field(min_length=1, max_length=1000)
    evidence: str = Field(min_length=1, max_length=1000)


class AnswerAssessment(Schema):
    source_index: int = Field(ge=0, le=39)
    relevance: Literal['relevant', 'partially_relevant', 'irrelevant', 'uncertain']
    relevance_reason: str = Field(min_length=1, max_length=1000)
    qualities: list[QualityAssessment] = Field(min_length=1, max_length=8)
    strengths: list[Finding] = Field(max_length=5)
    concerns: list[Finding] = Field(max_length=5)
    missing_information: list[str] = Field(max_length=5)
    uncertainty: Literal['low', 'medium', 'high']
    recommendation: Literal['recruiter_review', 'clarify_with_candidate']


class Evaluation(Schema):
    assessments: list[AnswerAssessment] = Field(max_length=40)


def development_evaluation(sources: list[dict]) -> Evaluation:
    """Offline example only. Quotes are taken directly from the submitted answer."""
    return Evaluation(assessments=[AnswerAssessment(
        source_index=index, relevance='uncertain',
        relevance_reason='Development mode does not make semantic relevance decisions.',
        qualities=[QualityAssessment(quality='communication', assessment='Development example records the response for human review.',
                                     evidence=[s['answer'][:160]], support='unclear')],
        strengths=[], concerns=[], missing_information=['Qualitative interpretation requires recruiter review.'],
        uncertainty='high', recommendation='recruiter_review') for index, s in enumerate(sources)])


def evaluate_answers(sources: list[dict], provider: str | None = None) -> dict:
    selected = provider or settings.ai_mode
    provenance = {'provider': selected, 'model': settings.groq_model if selected == 'groq' else None}
    if not sources:
        return {**provenance, 'status': 'not_applicable', 'assessments': []}
    if selected == 'development':
        result = development_evaluation(sources)
    elif selected == 'groq':
        indexed_sources = [{'source_index': index, 'question': source['question'], 'answer': source['answer']}
                           for index, source in enumerate(sources)]
        request_data = {'responses': indexed_sources}
        for attempt in range(2):
            result, used_provider, used_model = gemini.fallback_request_with_provider(
                EVALUATION_PROMPT, request_data, Evaluation)
            provenance = {'provider': used_provider, 'model': used_model}
            indexes = [assessment.source_index for assessment in result.assessments]
            if len(indexes) == len(sources) and set(indexes) == set(range(len(sources))):
                break
            if attempt == 0:
                request_data = {**request_data, 'validation_feedback':
                                f'Return exactly one assessment for every source_index from 0 to {len(sources) - 1}. '
                                'Do not omit, repeat, or invent an index.'}
        else:
            raise HTTPException(502, 'Evaluation omitted or duplicated a response. Retry the evaluation.')
    else:
        raise HTTPException(422, 'Unsupported AI provider.')
    originals = {s['source_id']: s['answer'] for s in sources}
    if selected == 'development':
        indexes = [a.source_index for a in result.assessments]
        if len(indexes) != len(sources) or set(indexes) != set(range(len(sources))):
            raise HTTPException(502, 'Evaluation omitted or duplicated a response. Retry the evaluation.')
    for assessment in result.assessments:
        source_id = sources[assessment.source_index]['source_id']
        quotes = [finding.evidence for finding in assessment.strengths + assessment.concerns]
        for quality in assessment.qualities:
            if quality.support != 'unclear' and not quality.evidence:
                raise HTTPException(502, 'Evaluation lacks supporting evidence. Retry the evaluation.')
            quotes.extend(quality.evidence)
        if any(not quote.strip() or quote not in originals[source_id] for quote in quotes):
            raise HTTPException(502, 'Evaluation evidence did not match the candidate response. Retry the evaluation.')
    points = {'relevant': 100, 'partially_relevant': 50, 'irrelevant': 0, 'uncertain': 50}
    counts = {kind: sum(item.relevance == kind for item in result.assessments)
              for kind in points}
    score = round(sum(points[item.relevance] for item in result.assessments) / len(result.assessments))
    assessments = []
    for assessment in result.assessments:
        value = assessment.model_dump(exclude={'source_index'})
        value['source_id'] = sources[assessment.source_index]['source_id']
        assessments.append(value)
    return {**provenance, 'status': 'complete', 'relevance_score': score,
            'relevance_summary': counts, 'assessments': assessments}
