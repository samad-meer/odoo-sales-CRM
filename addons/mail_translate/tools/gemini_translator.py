"""Translation by Gemini, through Google's Gemini API (generateContent, REST)."""
import json
import logging

import requests

from .common import TranslationError

_logger = logging.getLogger(__name__)

ENDPOINT = 'https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent'


def _gemini_schema(schema):
    """The schema without additionalProperties, which the Gemini API's JSON schema
    support doesn't need."""
    if isinstance(schema, dict):
        return {key: _gemini_schema(value) for key, value in schema.items() if key != 'additionalProperties'}
    if isinstance(schema, list):
        return [_gemini_schema(value) for value in schema]
    return schema


def _error(response):
    """TranslationError for a response that isn't a success."""
    try:
        error = response.json().get('error') or {}
    except ValueError:
        error = {}
    detail = error.get('message') or response.reason or ''
    reasons = {info.get('reason') for info in error.get('details') or [] if isinstance(info, dict)}
    if response.status_code in (401, 403) or 'API_KEY_INVALID' in reasons or 'API key' in detail:
        return TranslationError('auth', detail)
    if response.status_code == 404:
        return TranslationError('model', detail)
    if response.status_code == 429:
        return TranslationError('rate', detail)
    return TranslationError('other', f'{response.status_code} {detail}'.strip())


def translate(api_key, model, system, text, schema, timeout):
    """The JSON object the model writes for text, following schema (a dict).
    Raises TranslationError."""
    payload = {
        'systemInstruction': {'parts': [{'text': system}]},
        'contents': [{'role': 'user', 'parts': [{'text': text}]}],
        'generationConfig': {
            'responseMimeType': 'application/json',
            'responseJsonSchema': _gemini_schema(schema),
        },
    }
    try:
        response = requests.post(
            ENDPOINT % model, json=payload, headers={'x-goog-api-key': api_key}, timeout=timeout)
    except requests.Timeout as error:
        raise TranslationError('timeout') from error
    except requests.RequestException as error:
        raise TranslationError('connection', str(error)) from error
    if response.status_code != 200:
        raise _error(response)

    try:
        data = response.json()
    except ValueError as error:
        raise TranslationError('invalid') from error
    block_reason = (data.get('promptFeedback') or {}).get('blockReason')
    if block_reason:
        raise TranslationError('refused', block_reason)
    candidates = data.get('candidates') or []
    if not candidates:
        raise TranslationError('empty')
    candidate = candidates[0]
    finish_reason = candidate.get('finishReason')
    if finish_reason == 'MAX_TOKENS':
        raise TranslationError('too_long')
    if finish_reason not in (None, 'STOP'):
        raise TranslationError('refused', finish_reason)
    parts = (candidate.get('content') or {}).get('parts') or []
    answer = ''.join(part.get('text', '') for part in parts if not part.get('thought'))
    if not answer:
        raise TranslationError('empty')
    try:
        return json.loads(answer)
    except ValueError as error:
        _logger.warning("Translation by %s: not JSON: %.200s", model, answer)
        raise TranslationError('invalid') from error
