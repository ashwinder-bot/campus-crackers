from typing import Protocol

from app.core.config import Settings


class LLM(Protocol):
    def complete(self, system: str, user: str, json_mode: bool = False) -> str: ...


class OpenAILLM:
    def __init__(self, api_key: str, model: str):
        from openai import OpenAI

        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is not set; cannot generate answers.")
        self._client = OpenAI(api_key=api_key)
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
    return OpenAILLM(settings.openai_api_key, settings.openai_model)
