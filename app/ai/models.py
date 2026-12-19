"""Build Pydantic AI models with the API key from Settings.

A model string like "anthropic:claude-sonnet-5-5" makes Pydantic AI read
ANTHROPIC_API_KEY from the process environment, but pydantic-settings reads `.env`
into Settings without exporting it. Pass the key explicitly instead.
"""

from pydantic_ai.models import Model
from pydantic_ai.models.anthropic import AnthropicModel
from pydantic_ai.providers.anthropic import AnthropicProvider

from app.config import get_settings


def build_model(model: str) -> Model | str:
    key = get_settings().anthropic_api_key
    provider, _, name = model.partition(":")
    if provider == "anthropic" and name and key:
        return AnthropicModel(name, provider=AnthropicProvider(api_key=key))
    # No key in Settings (tests, or the key is a real env var): let Pydantic AI resolve it.
    return model
