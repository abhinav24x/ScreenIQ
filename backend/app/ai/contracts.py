from pydantic import Field

from app.schemas.screening import QuestionInput, Requirements, Schema


class ExtractedBrief(Schema):
    title: str = Field(min_length=1, max_length=200)
    company: str = Field(max_length=200)
    location: str = Field(max_length=200)
    requirements: Requirements


class GeneratedQuestions(Schema):
    questions: list[QuestionInput] = Field(min_length=1, max_length=5)
