from app.ai.contracts import ExtractedBrief, GeneratedQuestions
from app.schemas.screening import Requirements


def extract(brief: str) -> ExtractedBrief:
    title = brief.splitlines()[0].strip()[:200] if brief.strip() else "Draft role"
    return ExtractedBrief(title=title, company="", location="", requirements=Requirements(
        ambiguities=["Development mode cannot reliably extract arbitrary briefs. Review and enter requirements manually."],
        proposed_interpretation="Replace the draft title and configure requirements before publishing."))


def generate(requirements: Requirements, title: str = "this role") -> GeneratedQuestions:
    r = requirements.rules
    fields = []

    def field(key, label, kind, signal):
        return {"key": key, "label": label, "answer_type": kind, "signal": signal}

    if r.min_experience_years is not None:
        fields.append(field("years", "Years of relevant experience", "numeric", "experience_years"))
    if r.banking_min_years is not None:
        fields.append(field("bank", "Have you worked in banking?", "yes_no", "banking_experience"))
    if r.require_rotating_shifts:
        fields.append(field("shifts", "Can you work rotating shifts?", "yes_no", "rotating_shifts"))
    if r.require_weekends:
        fields.append(field("weekends", "Can you work weekends?", "yes_no", "weekends"))
    if requirements.salary_requested or r.salary_ceiling is not None:
        fields.append(field("salary", "What is your salary expectation? Include currency and period.", "short_text", "salary"))
    if r.required_language:
        fields.append(field("language", "Which languages can you use professionally?", "short_text", "language"))
    questions = []
    if fields:
        # Group related fields to leave room for open-ended questions.
        if requirements.max_questions == 1:
            groups = [fields]
        else:
            groups = [fields] if requirements.max_questions < 4 else [
                group for group in ([f for f in fields if f["signal"] in {"experience_years", "banking_experience"}],
                                    [f for f in fields if f["signal"] in {"rotating_shifts", "weekends"}],
                                    [f for f in fields if f["signal"] in {"salary", "language"}]) if group]
        for group in groups:
            if len(group) == 1:
                f = group[0]
                questions.append({"text": f["label"], "answer_type": f["answer_type"], "signal": f["signal"]})
            else:
                questions.append({"text": "Please provide the following details.", "answer_type": "structured", "fields": group})
    topics = [*requirements.mandatory, *requirements.preferred, *requirements.behavioural]
    prompts = [f"Describe your experience with this requirement for {title}: {topic}" for topic in topics if topic.strip()]
    prompts.append(f"What interests you about the {title} role?")
    for text in prompts:
        if len(questions) < requirements.max_questions:
            questions.append({"text": text, "answer_type": "long_text"})
    return GeneratedQuestions.model_validate({"questions": questions})
