"""Gemini JSON adapter. Called only by provider fallback."""
import json
import logging
from typing import TypeVar

import httpx
from fastapi import HTTPException
from pydantic import BaseModel, ValidationError

from app.core.config import settings
from app.ai.groq import GroqHTTPException

T = TypeVar('T', bound=BaseModel)
logger = logging.getLogger(__name__)
GEMINI_ENDPOINT = 'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent'
GEMINI_ERROR_STATUSES = {
    'INVALID_ARGUMENT', 'UNAUTHENTICATED', 'PERMISSION_DENIED', 'NOT_FOUND',
    'RESOURCE_EXHAUSTED', 'FAILED_PRECONDITION', 'ABORTED', 'INTERNAL',
    'UNAVAILABLE', 'DEADLINE_EXCEEDED',
}


def provider_json_schema(schema: type[BaseModel]) -> dict:
    """Keep the constrained-decoding schema small; Pydantic enforces omitted bounds locally."""
    def simplify(value):
        if isinstance(value, dict):
            return {key: simplify(item) for key, item in value.items()
                    if key not in {'minItems', 'maxItems'}}
        if isinstance(value, list):
            return [simplify(item) for item in value]
        return value

    return simplify(schema.model_json_schema())


def request_json(instructions: str, data: dict, schema: type[T]) -> T:
    key = settings.gemini_api_key.get_secret_value().strip()
    if not key:
        raise HTTPException(503, 'Gemini fallback is unavailable because GEMINI_API_KEY is not configured.')
    endpoint = GEMINI_ENDPOINT.format(model=settings.gemini_model)
    output_schema = provider_json_schema(schema)
    payload = {
        'systemInstruction': {'parts': [{'text': instructions + json.dumps(output_schema)}]},
        'contents': [{'role': 'user', 'parts': [{'text': json.dumps(data, ensure_ascii=False)}]}],
        'generationConfig': {
            'responseMimeType': 'application/json',
            'responseJsonSchema': output_schema,
            'maxOutputTokens': 4096,
            'temperature': 0.2,
        },
    }
    response = None
    for attempt in range(2):
        try:
            response = httpx.post(endpoint, headers={'x-goog-api-key': key}, json=payload, timeout=60.0)
            response.raise_for_status()
            break
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            try:
                error = exc.response.json().get('error', {})
                provider_status = error.get('status') if isinstance(error, dict) else None
            except ValueError:
                provider_status = None
            provider_status = provider_status if provider_status in GEMINI_ERROR_STATUSES else 'unknown'
            retryable = status == 429 or status >= 500
            if retryable and attempt == 0:
                logger.warning('Gemini transient failure status=%s reason=%s model=%s retry=1',
                               status, provider_status, settings.gemini_model)
                continue
            logger.warning('Gemini fallback failed status=%s reason=%s model=%s',
                           status, provider_status, settings.gemini_model)
            raise HTTPException(503, f'Gemini fallback returned HTTP {status}. Check Gemini configuration or availability.') from None
        except httpx.RequestError:
            if attempt == 0:
                logger.warning('Gemini transient failure reason=connection_or_timeout model=%s retry=1',
                               settings.gemini_model)
                continue
            logger.warning('Gemini fallback failed reason=connection_or_timeout model=%s', settings.gemini_model)
            raise HTTPException(503, 'Gemini fallback could not be reached. Try again later.') from None
    try:
        content = response.json()['candidates'][0]['content']['parts'][0]['text']
    except (ValueError, KeyError, IndexError, TypeError):
        logger.warning('Gemini fallback returned invalid structured response reason=missing_text model=%s',
                       settings.gemini_model)
        raise HTTPException(502, 'Gemini fallback returned an invalid structured response.') from None
    try:
        return schema.model_validate_json(content)
    except ValidationError:
        logger.warning('Gemini fallback returned invalid structured response reason=schema_validation model=%s',
                       settings.gemini_model)
        raise HTTPException(502, 'Gemini fallback returned an invalid structured response.') from None
    except ValueError:
        logger.warning('Gemini fallback returned invalid structured response reason=invalid_json model=%s',
                       settings.gemini_model)
        raise HTTPException(502, 'Gemini fallback returned an invalid structured response.') from None


def fallback_request_with_provider(instructions: str, data: dict, schema: type[T]) -> tuple[T, str, str]:
    from app.ai import groq

    exc = None
    for attempt in range(2):
        try:
            result = groq.request_json(instructions, data, schema)
            logger.info('AI provider handled request provider=Groq')
            return result, 'groq', settings.groq_model
        except GroqHTTPException as failure:
            exc = failure
            # 429 is an immediate quota/rate fallback. Retry only transient 5xx
            # and transport errors, with one bounded retry.
            if failure.provider_status == 429:
                break
            retryable = failure.retryable
            if not retryable or attempt == 1:
                break
            logger.warning('Groq transient failure retry attempt=%s', attempt + 1)
    if exc is not None:
        if not exc.retryable:
            raise exc
        logger.warning('AI provider fallback primary=Groq secondary=Gemini')
        try:
            result = request_json(instructions, data, schema)
        except HTTPException:
            logger.warning('AI provider request failed provider=Gemini after Groq fallback')
            raise
        logger.info('AI provider handled request provider=Gemini fallback_from=Groq')
        return result, 'gemini', settings.gemini_model
    raise HTTPException(503, 'AI request failed before a provider could complete it.')


def fallback_request(instructions: str, data: dict, schema: type[T]) -> T:
    result, _, _ = fallback_request_with_provider(instructions, data, schema)
    return result
