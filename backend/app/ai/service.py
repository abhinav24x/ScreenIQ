import re

from app.ai import development, groq
from app.ai.contracts import ExtractedBrief, GeneratedQuestions
from app.ai.brief_data import AMOUNT, prepare_brief
from app.ai.prompts import EXTRACTION, QUESTIONS
from app.ai.responsible import AGE_PATTERN, check_questions, flag_age_criteria
from app.core.config import settings
from app.schemas.screening import Requirements


def metadata() -> dict:
    return {"provider": settings.ai_mode, "model": settings.groq_model if settings.ai_mode == "groq" else None}


def extract_brief(brief: str) -> ExtractedBrief:
    if settings.ai_mode == "development":
        result = development.extract(brief)
    else:
        public_brief, ceiling = prepare_brief(brief)
        result = groq.request_json(EXTRACTION, {"hiring_brief": public_brief}, ExtractedBrief)
        result.requirements.rules.salary_ceiling = ceiling
    flag_age_criteria(result.requirements)
    if AGE_PATTERN.search(brief) and not result.requirements.inappropriate_criteria:
        result.requirements.inappropriate_criteria.append("Age-related criterion excluded from screening.")
    if re.search(r"\b(freshers?|graduates? without experience|no experience (?:is )?(?:required|needed))\b", brief, re.I) and re.search(
        r"\b(?:\d+|one|two|three|four|five)\s*(?:\+\s*)?years?\b", brief, re.I
    ):
        requirements = result.requirements
        warning = "Experience thresholds and entry-level eligibility need recruiter confirmation."
        if not requirements.ambiguities:
            requirements.ambiguities.append(warning)
        if not requirements.proposed_interpretation:
            requirements.proposed_interpretation = "Consider a separate entry-level category and confirm the experience thresholds."
        requirements.ambiguity_resolution = ""
        requirements.rules.min_experience_years = None
        requirements.rules.banking_min_years = None
        requirements.rules.allow_freshers = None
    return result


def generate_questions(title: str, requirements: Requirements, feedback: str | None = None) -> GeneratedQuestions:
    if settings.ai_mode == "development":
        result = development.generate(requirements)
    else:
        # The confidential ceiling and raw brief are never sent to question generation.
        public = requirements.model_dump(exclude={"inappropriate_criteria", "ambiguities", "proposed_interpretation", "ambiguity_resolution"})
        public["rules"].pop("salary_ceiling", None)
        def redact(value):
            if isinstance(value, str):
                return AMOUNT.sub("[amount withheld]", value)
            if isinstance(value, list):
                return [redact(item) for item in value]
            if isinstance(value, dict):
                return {key: redact(item) for key, item in value.items()}
            return value

        data = {"title": redact(title), "requirements": redact(public)}
        if feedback:
            data['validation_feedback'] = feedback
        result = groq.request_json(QUESTIONS, data, GeneratedQuestions)
    check_questions(result.questions, requirements.rules.salary_ceiling)
    return result

