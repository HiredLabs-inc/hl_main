from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from dataclasses import dataclass, field


class ProviderError(Exception):
    pass


@dataclass
class ChatResult:
    # {"role": "assistant", "content": ...,
    #  "tool_calls": [{"function": {"name", "arguments"}}]}
    message: dict
    input_tokens: int = 0
    output_tokens: int = 0
    # From Google Search grounding: the sources Gemini
    # cited, [{"title", "uri", "snippets"}], and Google's search-suggestions HTML
    sources: list = field(default_factory=list)
    suggestions: str = ""


class ChatProvider:
    """A chat API adapter, using Ollama/OpenAI-shaped messages.

    Messages have role, content, and tool_calls with arguments as a dict; tool
    replies are {"role": "tool", "tool_name", "content"}. Each call's `options`
    (temperature, top_p, top_k, max_output_tokens, thinking_budget,
    google_search) are mapped where the API has them.
    """

    def __init__(self, base_url="", api_key="", timeout=None):
        self.base_url = base_url
        self.api_key = api_key

    @classmethod
    def from_config(cls, config, timeout=None):
        """A provider for a ProviderConfig whose key has been checked."""
        return cls(base_url=config.base_url, api_key=config.api_key(), timeout=timeout)

    def chat(self, model, messages, tools, options=None) -> ChatResult:
        raise NotImplementedError


def call_with_limit(func, seconds, model=""):
    """func(), run in a thread that is abandoned after `seconds`.

    func mustn't use the database: the thread can't see the caller's transaction.

    Raises:
        ProviderError: func didn't return in time.
    """
    executor = ThreadPoolExecutor(max_workers=1)
    future = executor.submit(func)
    try:
        return future.result(timeout=max(seconds, 0))
    except FutureTimeout:
        raise ProviderError(
            f"{model or 'The model'} didn't answer within {seconds:.3g} s."
        ) from None
    finally:
        executor.shutdown(wait=False)
