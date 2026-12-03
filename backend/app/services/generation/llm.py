from typing import Protocol

from app.core.config import Settings


class LLM(Protocol):
    def complete(self, system: str, user: str, json_mode: bool = False) -> str: ...


class OpenAILLM:
    """Chat client for OpenAI, or any OpenAI-compatible endpoint (Gemini) via base_url."""

    def __init__(self, api_key: str, model: str, base_url: str | None = None, key_name: str = "OPENAI_API_KEY"):
        from openai import OpenAI

        if not api_key:
            raise RuntimeError(f"{key_name} is not set; cannot generate answers.")
        self._client = OpenAI(api_key=api_key, base_url=base_url, max_retries=6, timeout=45)  # SDK backs off on 429 (free-tier limits)
        self.model = model

    def complete(self, system: str, user: str, json_mode: bool = False) -> str:
        kwargs = {"response_format": {"type": "json_object"}} if json_mode else {}
        resp = self._client.chat.completions.create(
            model=self.model, temperature=0,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            **kwargs,
        )
        return resp.choices[0].message.content or ""


def build_llm(settings: Settings) -> LLM:
    return OpenAILLM(settings.api_key, settings.chat_model, settings.base_url, settings.key_env_name)
