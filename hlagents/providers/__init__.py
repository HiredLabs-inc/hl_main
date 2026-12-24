"""Chat providers, one adapter per ProviderConfig.Kind, with one message format."""

from .base import ChatProvider, ChatResult, ProviderError, call_with_limit
from .gemini import GeminiProvider

__all__ = [
    "ChatProvider",
    "ChatResult",
    "ProviderError",
    "call_with_limit",
    "get_provider",
]


def get_provider(config, timeout=None) -> ChatProvider:
    """A provider for a ProviderConfig.

    Args:
        timeout: Seconds per call; each adapter has its own default.
    """
    if problem := config.key_problem():
        raise ProviderError(problem)
    return _provider_class(config.kind).from_config(config, timeout=timeout)


def _provider_class(kind) -> type[ChatProvider]:
    if kind == "gemini":
        return GeminiProvider
    if kind == "ollama":
        # The package is only in dev images
        try:
            from .ollama import OllamaProvider
        except ModuleNotFoundError as error:
            raise ProviderError("Ollama isn't available here.") from error
        return OllamaProvider
    raise KeyError(kind)
