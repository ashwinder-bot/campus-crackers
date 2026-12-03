from typing import Protocol

from app.core.config import Settings


class LLM(Protocol):
    def complete(self, system: str, user: str, json_mode: bool = False) -> str: ...


class OpenAILLM:
    """Chat client for OpenAI, or any OpenAI-compatible endpoint (Gemini) via base_url."""

    def __init__(self, api_key: str, model: str, base_url: str | None = None, key_name: str = "OPENAI_API_KEY",
                 fallback_model: str | None = None):
        from openai import OpenAI

        if not api_key:
            raise RuntimeError(f"{key_name} is not set; cannot generate answers.")
        self._client = OpenAI(api_key=api_key, base_url=base_url, max_retries=2, timeout=30)
        self.model = model
        self.fallback_model = fallback_model

    def _call(self, model: str, system: str, user: str, kwargs: dict) -> str:
        resp = self._client.chat.completions.create(
            model=model, temperature=0,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            **kwargs,
        )
        return resp.choices[0].message.content or ""

    def complete(self, system: str, user: str, json_mode: bool = False) -> str:
        from openai import APIConnectionError, APIStatusError, APITimeoutError

        kwargs = {"response_format": {"type": "json_object"}} if json_mode else {}
        try:
            return self._call(self.model, system, user, kwargs)
        except (APIStatusError, APIConnectionError, APITimeoutError) as e:
            # Fall back only for outages/rate limits/removed models, never for bad requests.
            transient = not isinstance(e, APIStatusError) or e.status_code >= 500 or e.status_code in (404, 429)
            if not (self.fallback_model and transient):
                raise
            return self._call(self.fallback_model, system, user, kwargs)


def build_llm(settings: Settings) -> LLM:
    return OpenAILLM(settings.api_key, settings.chat_model, settings.base_url, settings.key_env_name, settings.fallback_model)
