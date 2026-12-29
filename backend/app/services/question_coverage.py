from app.schemas.screening import QuestionInput, Requirements


def configured_question_rules(requirements: Requirements) -> dict[str, tuple[str, str]]:
    """Return the signal, display label, and answer type for every configured rule."""
    rules = requirements.rules
    configured: dict[str, tuple[str, str]] = {}
    if rules.min_experience_years is not None:
        years = f"{rules.min_experience_years:g}"
        configured["experience_years"] = (f"Minimum experience ({years} years)", "numeric")
    elif rules.banking_min_years is not None:
        configured["experience_years"] = ("Experience years for banking exception", "numeric")
    if rules.require_rotating_shifts:
        configured["rotating_shifts"] = ("Rotating shifts", "yes_no")
    if rules.require_weekends:
        configured["weekends"] = ("Weekends", "yes_no")
    if rules.banking_min_years is not None:
        configured["banking_experience"] = ("Banking experience exception", "yes_no")
    if requirements.salary_requested or rules.salary_ceiling is not None:
        configured["salary"] = ("Salary expectations", "short_text")
    if rules.required_language:
        configured["language"] = (f"Required language: {rules.required_language}", "short_text")
    for criterion in rules.criteria:
        answer_type = {"review": "long_text", "confirmation": "yes_no", "minimum_years": "numeric"}[criterion.assessment]
        configured[f"criterion:{criterion.id}"] = (criterion.label, answer_type)
    return configured


def question_signal_answer_types(requirements: Requirements) -> dict[str, set[str]]:
    """Return supported answer types for signals in the current requirements."""
    types = {
        "experience_years": {"numeric"},
        "rotating_shifts": {"yes_no"}, "weekends": {"yes_no"},
        "salary": {"numeric", "short_text"}, "language": {"short_text", "multiple_choice"},
    }
    if requirements.rules.banking_min_years is not None:
        types["banking_experience"] = {"yes_no"}
    for criterion in requirements.rules.criteria:
        types[f"criterion:{criterion.id}"] = {
            "review": {"long_text", "short_text"},
            "confirmation": {"yes_no"},
            "minimum_years": {"numeric"},
        }[criterion.assessment]
    return types


def question_coverage(requirements: Requirements, questions: list[QuestionInput]) -> list[dict[str, str]]:
    unconditional_signals = {
        part.signal
        for question in questions
        if question.branch is None
        for part in (question.fields if question.answer_type == "structured" else [question])
    }
    return [
        {"signal": signal, "label": label, "answer_type": answer_type}
        for signal, (label, answer_type) in configured_question_rules(requirements).items()
        if signal not in unconditional_signals
    ]
