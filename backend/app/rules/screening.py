from app.schemas.screening import Requirements
from math import isfinite


def evaluate(requirements: Requirements, signals: dict[str, object], complete: bool) -> dict:
    """Evaluate explicit answers only. Missing data never becomes a passing answer."""
    rules = requirements.rules
    checks: list[dict] = []

    def add(rule: str, state: str, reason: str, evidence: dict):
        checks.append({"rule": rule, "state": state, "reason": reason, "evidence": evidence})

    for required, key in ((rules.require_rotating_shifts, "rotating_shifts"), (rules.require_weekends, "weekends")):
        if required:
            value = signals.get(key)
            state = "pass" if value is True else "fail" if value is False else "missing"
            add(key, state, "Mandatory availability check", {key: value})

    if rules.min_experience_years is not None:
        years = signals.get("experience_years")
        banking = signals.get("banking_experience")
        evidence = {"experience_years": years, "banking_experience": banking}
        if not isinstance(years, (int, float)) or isinstance(years, bool):
            state, reason = "missing", "Experience duration is unavailable"
        elif years == 0 and rules.allow_freshers is True:
            state, reason = "pass", "Recruiter-approved fresher category"
        elif years == 0 and rules.allow_freshers is None:
            state, reason = "review", "Fresher treatment requires recruiter review"
        elif years >= rules.min_experience_years:
            state, reason = "pass", "Standard experience requirement met"
        elif rules.banking_min_years is not None and years >= rules.banking_min_years and banking is True:
            state, reason = "pass", "Banking experience exception met"
        elif rules.banking_min_years is not None and years >= rules.banking_min_years and banking is None:
            state, reason = "missing", "Banking experience is needed to assess the exception"
        else:
            state, reason = "fail", "Experience requirement not met"
        add("experience", state, reason, evidence)

    salary = signals.get("salary")
    if requirements.salary_requested or rules.salary_ceiling is not None:
        if not isinstance(salary, (int, float)) or isinstance(salary, bool) or salary <= 0:
            add("salary", "review", "Salary expectation requires clarification", {"salary": salary})
        elif rules.salary_ceiling is not None and salary > rules.salary_ceiling:
            add("salary", "fail", "Expectation exceeds configured budget", {"salary": salary})
        else:
            add("salary", "pass", "Salary expectation recorded", {"salary": salary})

    if rules.required_language:
        language = signals.get("language")
        if not isinstance(language, str) or not language.strip():
            state = "missing"
        else:
            languages = {part.strip().casefold() for part in language.split(",")}
            state = "pass" if rules.required_language.casefold() in languages else "fail"
        add("language", state, "Mandatory language check", {"language": language})

    for criterion in rules.criteria:
        key = f"criterion:{criterion.id}"
        value = signals.get(key)
        evidence = {key: value}
        if value is None or (isinstance(value, str) and not value.strip()):
            state, reason = "missing", "Criterion response is unavailable"
        elif not criterion.approved or criterion.assessment == "review":
            state, reason = "review", "Criterion requires recruiter review"
        elif criterion.assessment == "confirmation":
            if not isinstance(value, bool):
                state, reason = "review", "Criterion response requires clarification"
            else:
                state = "pass" if value else "fail"
                reason = "Recruiter-approved confirmation criterion"
        else:
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value) or value < 0:
                state, reason = "review", "Experience duration requires clarification"
            else:
                state = "pass" if value >= criterion.minimum_years else "fail"
                reason = "Recruiter-approved experience threshold"
        add(key, state, reason, evidence)

    states = {check["state"] for check in checks}
    if "fail" in states:
        outcome = "does_not_meet"
    elif not complete or "missing" in states:
        outcome = "insufficient_information"
    elif "review" in states or not checks:
        outcome = "needs_review"
    else:
        outcome = "meets"
    return {"outcome": outcome, "checks": checks, "complete": complete, "decision": "recruiter_review"}
