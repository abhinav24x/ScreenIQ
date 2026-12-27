from math import isfinite


def has_response(value: object) -> bool:
    """Count explicit responses, including False, zero and short text."""
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, float):
        return isfinite(value)
    if isinstance(value, (bool, int)):
        return True
    return False


def completion_summary(questions, answers: dict[str, object], minimum_percent: int) -> dict:
    answered = 0
    for question in questions:
        value = answers.get(question.id)
        if question.answer_type == "structured":
            keys = [field["key"] for field in question.fields]
            present = isinstance(value, dict) and bool(keys) and all(has_response(value.get(key)) for key in keys)
        else:
            present = has_response(value)
        answered += int(present)
    total = len(questions)
    return {
        "answered": answered,
        "total": total,
        "percentage": round(100 * answered / total, 2) if total else 0,
        "minimum_percent": minimum_percent,
        "meets_threshold": total > 0 and 100 * answered >= minimum_percent * total,
    }


def apply_completion_policy(result: dict, completion: dict) -> dict:
    checks = [check for check in result["checks"] if check["rule"] != "completion"]
    if not completion["meets_threshold"]:
        checks.append({
            "rule": "completion", "state": "fail",
            "reason": "Screening completion is below the configured minimum.",
            "evidence": completion,
        })
        result = {**result, "outcome": "does_not_meet"}
    return {**result, "checks": checks, "completion": completion}
