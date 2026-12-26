from pydantic import Field

from app.schemas.screening import QuestionInput, Requirements, Schema
from app.core.limits import HARD_QUESTION_MAX


class ExtractedBrief(Schema):
    title: str = Field(min_length=1, max_length=200)
    company: str = Field(max_length=200)
    location: str = Field(max_length=200)
    requirements: Requirements


class GeneratedQuestions(Schema):
    questions: list[QuestionInput] = Field(min_length=1, max_length=HARD_QUESTION_MAX)


class QuestionEvidence(Schema):
    question_index: int = Field(ge=0, le=HARD_QUESTION_MAX - 1)
    quote: str = Field(min_length=1, max_length=500)
    rationale: str = Field(min_length=1, max_length=500)


class RelevanceReview(Schema):
    acceptable: bool
    issues: list[str] = Field(default_factory=list, max_length=10)
    evidence: list[QuestionEvidence] = Field(default_factory=list, max_length=HARD_QUESTION_MAX)
