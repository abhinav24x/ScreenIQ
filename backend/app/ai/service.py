import re
import json

from fastapi import HTTPException

from app.ai import development, groq, gemini
from app.ai.contracts import ExtractedBrief, GeneratedQuestions, RelevanceReview
from app.ai.brief_data import AMOUNT, prepare_brief
from app.ai.prompts import EXTRACTION, QUESTIONS, RELEVANCE
from app.ai.responsible import AGE_PATTERN, check_questions, flag_age_criteria
from app.core.config import settings
from app.schemas.screening import Requirements


def metadata() -> dict:
    return {"provider": settings.ai_mode, "model": settings.groq_model if settings.ai_mode == "groq" else None,
            "fallback_provider": "gemini" if settings.ai_mode == "groq" else None,
            "fallback_model": settings.gemini_model if settings.ai_mode == "groq" else None}


def request_json(instructions: str, data: dict, schema):
    return gemini.fallback_request(instructions, data, schema) if settings.ai_mode == "groq" else groq.request_json(instructions, data, schema)


def apply_explicit_experience_range(requirements: Requirements, brief: str) -> bool:
    match = re.search(
        r"(?im)^\s*experience\s*:\s*(\d+(?:\.\d+)?)\s*(?:-|–|—|to)\s*\d+(?:\.\d+)?\s*years?\b",
        brief,
    )
    if not match:
        return False
    minimum = float(match.group(1))
    if requirements.rules.min_experience_years == minimum:
        return False
    requirements.rules.min_experience_years = minimum
    return True


def validate_generated_questions(result: GeneratedQuestions, requested: int):
    if len(result.questions) != requested:
        raise HTTPException(422, f"Expected exactly {requested} questions; received {len(result.questions)}.")
    seen = set()
    for question in result.questions:
        texts = [field.label for field in question.fields] if question.answer_type == "structured" else [question.text]
        for text in texts:
            normalized = " ".join(re.findall(r"\w+", text.casefold()))
            if normalized in seen:
                raise HTTPException(422, "Generated questions contain duplicate prompts. Use distinct competencies.")
            seen.add(normalized)


def extract_brief(brief: str) -> ExtractedBrief:
    if settings.ai_mode == "development":
        result = development.extract(brief)
    else:
        public_brief, ceiling = prepare_brief(brief)
        result = request_json(EXTRACTION, {"hiring_brief": public_brief}, ExtractedBrief)
        result.requirements.rules.salary_ceiling = ceiling
        if result.requirements.rules.banking_min_years is not None and not re.search(
            r"\b(?:bank|banking)\b.{0,100}\b(?:\d+(?:\.\d+)?|one|two|three|four|five)\s*(?:\+\s*)?years?\b|"
            r"\b(?:\d+(?:\.\d+)?|one|two|three|four|five)\s*(?:\+\s*)?years?\b.{0,100}\b(?:bank|banking)\b",
            brief, re.I,
        ):
            result.requirements.rules.banking_min_years = None
    apply_explicit_experience_range(result.requirements, brief)
    flag_age_criteria(result.requirements)
    for criterion in result.requirements.rules.criteria:
        criterion.approved = False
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


def generate_questions(title: str, requirements: Requirements, feedback: str | None = None,
                       *, brief: str = "") -> GeneratedQuestions:
    if requirements.max_questions > settings.question_safety_max:
        raise HTTPException(422, f"Question count exceeds the system safety maximum of {settings.question_safety_max}.")
    if settings.ai_mode == "development":
        result = development.generate(requirements, title)
        validate_generated_questions(result, requirements.max_questions)
    else:
        if not brief.strip():
            raise HTTPException(422, "Add a hiring brief before generating questions.")
        # Keep confidential amounts out of both generation and review.
        public = requirements.model_dump(exclude={"inappropriate_criteria", "ambiguities", "proposed_interpretation", "ambiguity_resolution"})
        public["rules"].pop("salary_ceiling", None)
        public["rules"] = {
            key: value for key, value in public["rules"].items()
            if value is not None and not (key.startswith("require_") and value is False)
        }
        def redact(value):
            if isinstance(value, str):
                return AMOUNT.sub("[amount withheld]", value)
            if isinstance(value, list):
                return [redact(item) for item in value]
            if isinstance(value, dict):
                return {key: redact(item) for key, item in value.items()}
            return value

        public_brief, _ = prepare_brief(brief)
        data = {"title": redact(title), "brief": public_brief, "requirements": redact(public),
                "requested_question_count": requirements.max_questions}
        if feedback:
            data['validation_feedback'] = feedback
        result = request_json(QUESTIONS, data, GeneratedQuestions)
        # Providers can overproduce despite the explicit count constraint.
        # Keep the requested number before validation and relevance review so
        # an otherwise usable draft does not fail or persist extra questions.
        if len(result.questions) > requirements.max_questions:
            result.questions = result.questions[:requirements.max_questions]
        validate_generated_questions(result, requirements.max_questions)
        review_data = {key: value for key, value in data.items() if key != "validation_feedback"}
        review_data["questions"] = [
            question.model_dump(exclude_none=True, exclude_defaults=True)
            for question in result.questions
        ]
        sources = [data["title"], data["brief"], json.dumps(data["requirements"]["rules"], ensure_ascii=False)]
        for value in data["requirements"].values():
            if isinstance(value, str) and value:
                sources.append(value)
            elif isinstance(value, list):
                sources.extend(item for item in value if isinstance(item, str) and item)
        review_data["evidence_sources"] = sources
        review = request_json(RELEVANCE, review_data, RelevanceReview)
        if not review.acceptable or review.issues:
            raise HTTPException(422, "Question relevance review failed. " +
                                ("; ".join(review.issues) or "Review the brief and requirements."))
        if (sorted(item.question_index for item in review.evidence) != list(range(len(result.questions)))
                or any(not any(item.quote in source for source in sources) for item in review.evidence)):
            raise HTTPException(422, "Question relevance review did not provide valid evidence for every question.")
    check_questions(result.questions, requirements.rules.salary_ceiling)
    return result

