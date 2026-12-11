"""Chat providers, one adapter per ProviderConfig.Kind.

Every provider speaks the same message format (ChatProvider), so runs can
switch provider without touching the loop or stored conversations.
"""

from .base import ChatProvider, ChatResult, ProviderError, call_with_limit
from .gemini import GeminiProvider
from .ollama import OllamaProvider

__all__ = [
    "ChatProvider",
    "ChatResult",
    "ProviderError",
    "call_with_limit",
    "get_provider",
]

PROVIDERS = {
    "ollama": OllamaProvider,
    "gemini": GeminiProvider,
}


def get_provider(config, timeout=None) -> ChatProvider:
    """A provider for a ProviderConfig. `timeout` is seconds per call; each
    adapter has its own default."""
    if problem := config.key_problem():
        raise ProviderError(problem)
    return PROVIDERS[config.kind].from_config(config, timeout=timeout)
