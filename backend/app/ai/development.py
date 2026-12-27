import re

from app.ai.contracts import ExtractedBrief, GeneratedQuestions
from app.schemas.screening import Requirements
from fastapi import HTTPException


def extract(brief: str) -> ExtractedBrief:
    # Development mode only recognizes explicit role phrases. Long briefs need review.
    match = re.search(r"\b(?:screening (?:chat|flow|questions) for|hiring for|role:|job title:)\s*([^\n.,;]+?)(?=\s+at\s+|\s+live\s+by\s+|[\n.,;]|$)", brief, re.I)
    first_line = brief.splitlines()[0].strip() if brief.strip() else ""
    title = match.group(1).strip() if match else first_line if len(first_line) <= 80 and not re.search(r"[.!?]", first_line) else "Draft role"
    if not title or len(title) > 80:
        title = "Draft role"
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
    for criterion in r.criteria:
        kind, label = {
            "review": ("long_text", f"Describe your experience with {criterion.label}."),
            "confirmation": ("yes_no", f"Do you meet this requirement: {criterion.label}?"),
            "minimum_years": ("numeric", f"How many years of experience do you have with {criterion.label}?"),
        }[criterion.assessment]
        fields.append(field(f"c_{criterion.id}", label, kind, f"criterion:{criterion.id}"))
    questions = []
    if fields:
        groups = [fields[i:i + 8] for i in range(0, len(fields), 8)]
        if len(groups) > requirements.max_questions:
            raise HTTPException(422, "Increase the question limit to cover all configured criteria.")
        for group in groups:
            if len(group) == 1:
                f = group[0]
                questions.append({"text": f["label"], "answer_type": f["answer_type"], "signal": f["signal"]})
            else:
                questions.append({"text": "Please provide the following details.", "answer_type": "structured", "fields": group})
    topics = [*requirements.mandatory, *requirements.preferred, *requirements.behavioural]
    prompts = [f"Describe your experience with {topic}." for topic in dict.fromkeys(topics) if topic.strip()]
    prompts.extend(text.format(title=title) for text in (
        "What interests you about the {title} role?",
        "Describe a project relevant to the {title} role and your contribution.",
        "How do you prioritize competing tasks as a {title}?",
        "Describe how you respond to feedback on your work.",
        "How would you communicate a delay to a colleague?",
        "Describe a difficult problem you solved and how you approached it.",
        "How do you check the quality of your work?",
        "Describe a time you collaborated with others to complete a task.",
        "How do you approach learning a new process relevant to this role?",
        "Describe a decision you made when information was incomplete.",
        "How do you identify and communicate risks in your work?",
        "Describe how you organize your work when deadlines change.",
    ))
    for text in prompts:
        if len(questions) < requirements.max_questions:
            questions.append({"text": text, "answer_type": "long_text"})
    if len(questions) != requirements.max_questions:
        raise HTTPException(422, "Development mode has insufficient distinct prompts for this count. Use the AI provider.")
    return GeneratedQuestions.model_validate({"questions": questions})
