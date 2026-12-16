"""Translation by Claude, through Anthropic's Python library (the package anthropic)."""
import json
import logging

from .common import TranslationError

_logger = logging.getLogger(__name__)

try:
    import anthropic
except ImportError:
    anthropic = None

# Room for a long email in both directions; translations are far shorter.
MAX_TOKENS = 16000
# Translation needs little reasoning: the lowest effort is the cheapest and fastest.
EFFORT = 'low'


def translate(api_key, model, system, text, schema, timeout, http_client=None):
    """The JSON object the model writes for text, following schema (a dict).
    Raises TranslationError."""
    if anthropic is None:
        raise TranslationError('library', 'anthropic')
    client_options = {'api_key': api_key, 'timeout': timeout, 'max_retries': 2}
    if http_client is not None:
        client_options['http_client'] = http_client
    client = anthropic.Anthropic(**client_options)
    try:
        response = client.messages.create(
            model=model,
            max_tokens=MAX_TOKENS,
            system=system,
            messages=[{'role': 'user', 'content': text}],
            output_config={
                'effort': EFFORT,
                'format': {'type': 'json_schema', 'schema': schema},
            },
        )
    except anthropic.AuthenticationError as error:
        raise TranslationError('auth', error.message) from error
    except anthropic.PermissionDeniedError as error:
        raise TranslationError('auth', error.message) from error
    except anthropic.NotFoundError as error:
        raise TranslationError('model', error.message) from error
    except anthropic.RateLimitError as error:
        raise TranslationError('rate', error.message) from error
    except anthropic.BadRequestError as error:
        raise TranslationError('other', error.message) from error
    except anthropic.APIStatusError as error:
        raise TranslationError('other', f'{error.status_code} {error.message}') from error
    except anthropic.APITimeoutError as error:
        raise TranslationError('timeout') from error
    except anthropic.APIConnectionError as error:
        raise TranslationError('connection', str(error)) from error

    if response.stop_reason == 'refusal':
        category = response.stop_details.category if response.stop_details else ''
        raise TranslationError('refused', category or '')
    if response.stop_reason == 'max_tokens':
        raise TranslationError('too_long')
    answer = next((block.text for block in response.content if block.type == 'text'), '')
    if not answer:
        raise TranslationError('empty')
    try:
        return json.loads(answer)
    except ValueError as error:
        _logger.warning("Translation by %s: not JSON: %.200s", model, answer)
        raise TranslationError('invalid') from error
