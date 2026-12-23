import re

# Monetary amounts are handled locally so a confidential ceiling is not sent to Groq.
AMOUNT = re.compile(r"(?<![\w.])\d{1,3}(?:,\d{3})+(?:\.\d+)?(?!\d)|(?<![\w.])\d{3,}(?:\.\d+)?(?!\d)")
CEILING = re.compile(r"\b(?:max(?:imum)?|ceiling|budget|cap)\s*(?:salary|pay|is|of|:|=|\$|SGD|S\$|\s)*([\d,]+(?:\.\d+)?)", re.I)


def prepare_brief(brief: str) -> tuple[str, float | None]:
    ceiling = None
    for match in CEILING.finditer(brief):
        context = brief[max(0, match.start() - 60):match.end() + 35]
        if re.search(r"salary|budget|month|pay|compensation|confidential|don't tell", context, re.I) and not re.search(r"^\s*questions?\b", brief[match.end():], re.I):
            value = float(match.group(1).replace(",", ""))
            if value > 0:
                ceiling = value
                start, end = match.span(1)
                brief = brief[:start] + "[amount withheld]" + brief[end:]
                break
    return AMOUNT.sub("[amount withheld]", brief), ceiling
