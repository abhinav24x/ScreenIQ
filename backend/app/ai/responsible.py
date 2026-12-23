import re

from fastapi import HTTPException

AGE_PATTERN = re.compile(r"\b(?:age|aged|under\s+\d{1,2}|over\s+\d{1,2}|\d{1,2}[ -]year[ -]old|date of birth|birth ?date|younger|older applicants?)\b", re.I)


def flag_age_criteria(requirements):
    for name in ("mandatory", "preferred"):
        values = getattr(requirements, name)
        retained = []
        for value in values:
            if AGE_PATTERN.search(value):
                requirements.inappropriate_criteria.append(f"Excluded from screening: {value}")
            else:
                retained.append(value)
        setattr(requirements, name, retained)


def check_questions(questions, ceiling: float | None):
    for question in questions:
        texts = [question.text, *question.options]
        for field in question.fields:
            texts.extend([field.label, *field.options])
        for text in texts:
            if AGE_PATTERN.search(text):
                raise HTTPException(422, "Question contains an age-related criterion. Edit it before publishing.")
            if ceiling is not None and re.search(rf"(?<!\d){re.escape(format(ceiling, 'g'))}(?!\d)", text.replace(",", "")):
                raise HTTPException(422, "Question contains the confidential budget.")
