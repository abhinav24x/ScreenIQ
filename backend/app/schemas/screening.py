from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictFloat, StrictStr, model_validator
from app.core.limits import DEFAULT_QUESTION_COUNT, HARD_QUESTION_MAX

SimpleType = Literal["yes_no", "multiple_choice", "numeric", "short_text", "long_text"]
AnswerType = Literal["yes_no", "multiple_choice", "numeric", "short_text", "long_text", "structured"]
Signal = (Literal["general", "experience_years", "banking_experience", "rotating_shifts", "weekends", "salary", "language"]
          | Annotated[str, Field(pattern=r"^criterion:[a-z][a-z0-9_]{0,23}$")])


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True, allow_inf_nan=False)


class EligibilityCriterion(Schema):
    id: str = Field(pattern=r"^[a-z][a-z0-9_]{0,23}$")
    label: str = Field(min_length=1, max_length=100)
    source_quote: str = Field(default="", max_length=500)
    assessment: Literal["review", "confirmation", "minimum_years"] = "review"
    minimum_years: float | None = Field(default=None, ge=0, le=80)
    approved: bool = False

    @model_validator(mode="after")
    def check_threshold(self):
        if self.assessment == "minimum_years" and self.minimum_years is None:
            raise ValueError("A minimum-years criterion requires a threshold")
        if self.assessment != "minimum_years" and self.minimum_years is not None:
            raise ValueError("Only minimum-years criteria may have a threshold")
        return self


class RuleSettings(Schema):
    require_rotating_shifts: bool = False
    require_weekends: bool = False
    min_experience_years: float | None = Field(default=None, ge=0, le=80)
    banking_min_years: float | None = Field(default=None, ge=0, le=80)
    allow_freshers: bool | None = None
    salary_ceiling: float | None = Field(default=None, gt=0)
    required_language: str | None = Field(default=None, max_length=100)
    criteria: list[EligibilityCriterion] = Field(default_factory=list, max_length=8)

    @model_validator(mode="after")
    def unique_criteria(self):
        if len({item.id for item in self.criteria}) != len(self.criteria):
            raise ValueError("Eligibility criterion IDs must be unique")
        return self


class Requirements(Schema):
    openings: int = Field(default=1, ge=1)
    mandatory: list[str] = Field(default_factory=list)
    preferred: list[str] = Field(default_factory=list)
    experience: str = ""
    availability: str = ""
    salary_requested: bool = False
    languages: list[str] = Field(default_factory=list)
    behavioural: list[str] = Field(default_factory=list)
    max_questions: int = Field(default=DEFAULT_QUESTION_COUNT, ge=1, le=HARD_QUESTION_MAX)
    ambiguities: list[str] = Field(default_factory=list)
    proposed_interpretation: str = ""
    ambiguity_resolution: str = ""
    inappropriate_criteria: list[str] = Field(default_factory=list)
    rules: RuleSettings = Field(default_factory=RuleSettings)


class JobCreate(Schema):
    title: str = Field(min_length=1, max_length=200)
    company: str = Field(default="", max_length=200)
    location: str = Field(default="", max_length=200)
    brief: str = Field(default="", max_length=30000)
    requirements: Requirements = Field(default_factory=Requirements)


class Branch(Schema):
    question_position: int = Field(ge=0, le=HARD_QUESTION_MAX - 2)
    equals: StrictBool | StrictStr | StrictFloat


class FieldInput(Schema):
    key: str = Field(min_length=1, max_length=40, pattern=r"^[a-z][a-z0-9_]*$")
    label: str = Field(min_length=1, max_length=500)
    answer_type: SimpleType
    signal: Signal = "general"
    options: list[str] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def validate_options(self):
        if self.answer_type == "multiple_choice" and (len(self.options) < 2 or len(set(self.options)) != len(self.options)):
            raise ValueError("Multiple choice requires at least two distinct options")
        return self


class QuestionInput(Schema):
    text: str = Field(min_length=1, max_length=3000)
    answer_type: AnswerType
    options: list[str] = Field(default_factory=list, max_length=20)
    signal: Signal = "general"
    branch: Branch | None = None
    fields: list[FieldInput] = Field(default_factory=list, max_length=8)

    @model_validator(mode="after")
    def validate_options(self):
        if self.answer_type == "multiple_choice" and (len(self.options) < 2 or len(set(self.options)) != len(self.options)):
            raise ValueError("Multiple choice requires at least two distinct options")
        if self.answer_type == "structured":
            if self.signal != "general" or len(self.fields) < 2 or len({f.key for f in self.fields}) != len(self.fields):
                raise ValueError("Structured questions require at least two fields with unique keys and use field-level signals")
        elif self.fields:
            raise ValueError("Fields are only supported for structured questions")
        return self


class QuestionList(Schema):
    questions: list[QuestionInput] = Field(max_length=HARD_QUESTION_MAX)


class QuestionCoverageGap(Schema):
    signal: Signal
    label: str
    answer_type: SimpleType


class QuestionValidation(Schema):
    ready: bool
    missing_rules: list[QuestionCoverageGap]


class QuestionView(QuestionInput):
    id: str
    position: int


class JobView(Schema):
    id: str
    title: str
    company: str
    location: str
    brief: str
    requirements: Requirements
    status: str
    is_demo: bool = False
    created_at: datetime
    questions: list[QuestionView]


class CandidateCreate(Schema):
    name: str = Field(min_length=1, max_length=200)


class AnswerActivity(Schema):
    paste_count: int = Field(default=0, ge=0, le=10000)
    largest_paste_characters: int | None = Field(default=None, ge=0, le=1000000)
    displayed_at: datetime | None = None
    first_interaction_at: datetime | None = None
    submitted_at: datetime | None = None


class SubmitAnswer(Schema):
    question_id: str
    activity: AnswerActivity | None = None
    value: StrictBool | StrictFloat | StrictStr | None | dict[str, StrictBool | StrictFloat | StrictStr | None] = None


class CandidateQuestion(Schema):
    id: str
    text: str
    answer_type: AnswerType
    options: list[str]
    fields: list["CandidateField"]


class CandidateField(Schema):
    key: str
    label: str
    answer_type: SimpleType
    options: list[str]


CandidateQuestion.model_rebuild()


class SessionView(Schema):
    id: str
    job_id: str
    job_title: str
    status: str
    answered: int
    submitted: int
    total: int
    next_question: CandidateQuestion | None
    messages: list["SessionMessage"] = Field(default_factory=list)


class SessionMessage(Schema):
    question_id: str
    question: str
    answer: StrictBool | StrictFloat | StrictStr | None | dict[str, StrictBool | StrictFloat | StrictStr | None]
    field_labels: dict[str, str] = Field(default_factory=dict)


SessionView.model_rebuild()


class ScreeningInfo(Schema):
    id: str
    title: str
    company: str
    location: str
    question_count: int
