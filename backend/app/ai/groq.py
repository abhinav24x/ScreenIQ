import json
from typing import TypeVar

import httpx
from fastapi import HTTPException
from pydantic import BaseModel, ValidationError

from app.core.config import settings

T = TypeVar("T", bound=BaseModel)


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
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {key}"},
                json={"model": settings.groq_model, "messages": messages,
                      "response_format": {"type": "json_object"}, "temperature": 0.2},
                timeout=60.0,
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise HTTPException(503, f"Groq returned HTTP {exc.response.status_code}. Check the model, key or quota.") from None
        except httpx.RequestError:
            raise HTTPException(503, "Could not reach Groq. Try again later.") from None
        try:
            content = response.json()["choices"][0]["message"]["content"]
            return schema.model_validate_json(content)
        except (ValueError, KeyError, IndexError, TypeError, ValidationError):
            if attempt == 0:
                messages.append({"role": "user", "content": "Return valid JSON matching the provided schema exactly."})
    raise HTTPException(502, "Groq returned an invalid structured response.")
