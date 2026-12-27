from unittest.mock import patch

import httpx
import pytest
from fastapi import HTTPException
from pydantic import SecretStr

from app.ai.contracts import ExtractedBrief
from app.ai.gemini import fallback_request, provider_json_schema, request_json as gemini_request
from app.ai.groq import GroqHTTPException
from app.ai.groq import request_json as groq_request
from app.core.config import settings


def good_response():
    return ExtractedBrief(title='Analyst', company='', location='', requirements={})


def test_groq_success_skips_gemini():
    with patch('app.ai.groq.request_json', return_value=good_response()) as groq, \
         patch('app.ai.gemini.request_json') as gemini:
        assert fallback_request('instructions', {}, ExtractedBrief).title == 'Analyst'
    assert groq.call_count == 1 and gemini.call_count == 0


def test_429_uses_gemini_without_retry():
    with patch('app.ai.groq.request_json', side_effect=GroqHTTPException(503, 'rate_limit', True, 429)) as groq, \
         patch('app.ai.gemini.request_json', return_value=good_response()) as gemini:
        assert fallback_request('p', {}, ExtractedBrief).title == 'Analyst'
    assert groq.call_count == 1 and gemini.call_count == 1


def test_groq_json_validation_400_retries_once_then_uses_gemini(monkeypatch):
    monkeypatch.setattr(settings, 'groq_api_key', SecretStr('test-groq-key'))
    response = httpx.Response(400, request=httpx.Request('POST', 'https://example.test'),
                              json={'error': {'type': 'invalid_request_error',
                                              'code': 'json_validate_failed',
                                              'message': 'Generated JSON does not match expected schema'}})
    with patch('app.ai.groq.httpx.post', return_value=response) as http_post, \
         patch('app.ai.gemini.request_json', return_value=good_response()) as gemini:
        assert fallback_request('p', {}, ExtractedBrief).title == 'Analyst'
    assert http_post.call_count == 2 and gemini.call_count == 1


def test_other_groq_400_does_not_use_gemini(monkeypatch):
    monkeypatch.setattr(settings, 'groq_api_key', SecretStr('test-groq-key'))
    response = httpx.Response(400, request=httpx.Request('POST', 'https://example.test'),
                              json={'error': {'type': 'invalid_request_error',
                                              'code': 'invalid_request_error',
                                              'message': 'Invalid request'}})
    with patch('app.ai.groq.httpx.post', return_value=response), \
         patch('app.ai.gemini.request_json') as gemini:
        with pytest.raises(HTTPException):
            groq_request('p', {}, ExtractedBrief)
    gemini.assert_not_called()


@pytest.mark.parametrize('failure', [GroqHTTPException(503, 'server_error', True, 503),
                                     GroqHTTPException(503, 'connection_or_timeout', True)])
def test_transient_groq_failure_has_one_retry_then_fallback(failure):
    with patch('app.ai.groq.request_json', side_effect=[failure, failure]) as groq, \
         patch('app.ai.gemini.request_json', return_value=good_response()) as gemini:
        assert fallback_request('p', {}, ExtractedBrief).title == 'Analyst'
    assert groq.call_count == 2 and gemini.call_count == 1


@pytest.mark.parametrize('status', [400, 401, 403])
def test_non_retryable_groq_errors_never_call_gemini(status):
    with patch('app.ai.groq.request_json', side_effect=GroqHTTPException(503, 'classified', False, status)) as groq, \
         patch('app.ai.gemini.request_json') as gemini:
        with pytest.raises(HTTPException):
            fallback_request('p', {}, ExtractedBrief)
    assert groq.call_count == 1 and gemini.call_count == 0


def test_invalid_schema_from_groq_never_calls_gemini():
    with patch('app.ai.groq.request_json', side_effect=HTTPException(502, 'invalid schema')), \
         patch('app.ai.gemini.request_json') as gemini:
        with pytest.raises(HTTPException):
            fallback_request('p', {}, ExtractedBrief)
    gemini.assert_not_called()


def test_gemini_failure_is_clear_and_does_not_log_sensitive_content(monkeypatch, caplog):
    monkeypatch.setattr(settings, 'gemini_api_key', SecretStr('test-gemini-key'))
    response = httpx.Response(503, request=httpx.Request('POST', 'https://example.test'),
                              json={'error': {'message': 'private candidate details'}})
    with patch('app.ai.gemini.httpx.post', return_value=response):
        with pytest.raises(HTTPException, match='Gemini fallback returned HTTP 503'):
            gemini_request('private prompt', {'answer': 'private candidate details'}, ExtractedBrief)
    assert 'test-gemini-key' not in caplog.text and 'private candidate details' not in caplog.text


def test_gemini_retries_one_transient_503(monkeypatch):
    monkeypatch.setattr(settings, 'gemini_api_key', SecretStr('test-gemini-key'))
    unavailable = httpx.Response(503, request=httpx.Request('POST', 'https://example.test'),
                                  json={'error': {'status': 'UNAVAILABLE'}})
    success = httpx.Response(200, request=httpx.Request('POST', 'https://example.test'),
                             json={'candidates': [{'content': {'parts': [{'text': good_response().model_dump_json()}]}}]})
    with patch('app.ai.gemini.httpx.post', side_effect=[unavailable, success]) as post:
        assert gemini_request('p', {}, ExtractedBrief).title == 'Analyst'
    assert post.call_count == 2


def test_gemini_request_uses_provider_json_schema(monkeypatch):
    monkeypatch.setattr(settings, 'gemini_api_key', SecretStr('test-gemini-key'))
    response = httpx.Response(200, request=httpx.Request('POST', 'https://example.test'),
                              json={'candidates': [{'content': {'parts': [
                                  {'text': good_response().model_dump_json()}]}}]})
    with patch('app.ai.gemini.httpx.post', return_value=response) as post:
        result = gemini_request('p', {}, ExtractedBrief)
    assert result.title == 'Analyst'
    payload = post.call_args.kwargs['json']
    assert payload['generationConfig']['responseMimeType'] == 'application/json'
    output_schema = payload['generationConfig']['responseJsonSchema']
    assert output_schema == provider_json_schema(ExtractedBrief)
    assert 'maxItems' not in str(output_schema) and 'minItems' not in str(output_schema)
    assert payload['generationConfig']['maxOutputTokens'] == 4096


def test_gemini_key_is_not_required_when_groq_succeeds(monkeypatch):
    monkeypatch.setattr(settings, 'gemini_api_key', SecretStr(''))
    with patch('app.ai.groq.request_json', return_value=good_response()):
        assert fallback_request('p', {}, ExtractedBrief).title == 'Analyst'
