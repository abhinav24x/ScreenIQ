import json
import logging
from typing import TypeVar

import httpx
from fastapi import HTTPException
from pydantic import BaseModel, ValidationError

from app.core.config import settings

T = TypeVar("T", bound=BaseModel)
logger = logging.getLogger(__name__)
GROQ_ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"


class GroqHTTPException(HTTPException):
    """Compatibility HTTP error carrying safe fallback classification."""
    def __init__(self, status_code: int, detail: str, retryable: bool, provider_status: int | None = None):
        super().__init__(status_code=status_code, detail=detail)
        self.retryable = retryable
        self.provider_status = provider_status

# Provider error bodies can echo prompts or generated content. Log only known
# classifications and fixed descriptions of recognized messages.
ERROR_TYPES = {"invalid_request_error", "authentication_error", "permission_error",
               "rate_limit_error", "server_error", "api_error"}
ERROR_CODES = {"json_validate_failed", "model_not_found", "invalid_api_key",
               "rate_limit_exceeded", "context_length_exceeded", "invalid_request_error"}
MESSAGE_DESCRIPTIONS = (
    ("failed to generate json", "Failed to generate JSON"),
    ("generated json does not match", "Generated JSON does not match the expected schema"),
    ("maximum context length", "Maximum context length exceeded"),
    ("context length", "Context length error"),
    ("model not found", "Model not found"),
    ("does not exist", "Requested resource does not exist"),
    ("invalid api key", "Invalid API key"),
    ("rate limit", "Rate limit exceeded"),
    ("too large", "Request too large"),
    ("permission", "Permission denied"),
)


def error_details(response: httpx.Response) -> tuple[str, str, str]:
    try:
        body = response.json()
        error = body.get("error", {}) if isinstance(body, dict) else {}
        if not isinstance(error, dict):
            error = {}
    except ValueError:
        error = {}
    error_type = error.get("type")
    code = error.get("code")
    message = error.get("message")
    description = "Provider message withheld (unrecognized format)"
    if isinstance(message, str):
        lowered = message.casefold()
        description = next((label for phrase, label in MESSAGE_DESCRIPTIONS if phrase in lowered), description)
    return (error_type if isinstance(error_type, str) and error_type in ERROR_TYPES else "unknown",
            code if isinstance(code, str) and code in ERROR_CODES else "unknown", description)


def request_json(instructions: str, data: dict, schema: type[T]) -> T:
    key = settings.groq_api_key.get_secret_value().strip()
    if not key:
        raise HTTPException(503, "Groq is not configured. Set GROQ_API_KEY or select development mode.")
    system = instructions + json.dumps(schema.model_json_schema())
    messages = [{"role": "system", "content": system},
                {"role": "user", "content": json.dumps(data, ensure_ascii=False)}]
    for attempt in range(2):
        try:
            response = httpx.post(
                GROQ_ENDPOINT,
                headers={"Authorization": f"Bearer {key}"},
                json={"model": settings.groq_model, "messages": messages,
                      "response_format": {"type": "json_object"}, "temperature": 0.2},
                timeout=60.0,
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            error_type, code, message = error_details(exc.response)
            logger.warning(
                "Groq request failed status=%s type=%s code=%s model=%s endpoint=%s message=%s",
                exc.response.status_code, error_type, code, settings.groq_model, GROQ_ENDPOINT, message,
            )
            status = exc.response.status_code
            # Groq reports JSON constrained-output incompatibility as a 400
            # with this code. Treat it as recoverable through Gemini, while
            # keeping other client errors (bad key, model, malformed request)
            # non-fallback errors.
            fallbackable = status == 429 or status >= 500 or (status == 400 and code == "json_validate_failed")
            raise GroqHTTPException(503, f"Groq returned HTTP {status}. Check the model, key or quota.",
                                    fallbackable, provider_status=status) from None
        except httpx.RequestError as exc:
            raise GroqHTTPException(503, "Could not reach Groq. Try again later.", True) from exc
        try:
            content = response.json()["choices"][0]["message"]["content"]
            return schema.model_validate_json(content)
        except (ValueError, KeyError, IndexError, TypeError, ValidationError):
            if attempt == 0:
                messages.append({"role": "user", "content": "Return valid JSON matching the provided schema exactly."})
    raise HTTPException(502, "Groq returned an invalid structured response.")
