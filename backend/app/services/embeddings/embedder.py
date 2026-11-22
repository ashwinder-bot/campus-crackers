"""Embedding backends. `OpenAIEmbedder` is the real one; `HashEmbedder` is an
offline, purely lexical stand-in used for tests and plumbing smoke-tests only."""
import hashlib
import math
import re
from typing import Protocol

from app.core.config import Settings


class Embedder(Protocol):
    name: str

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class OpenAIEmbedder:
    def __init__(self, api_key: str, model: str, batch_size: int = 100):
        from openai import OpenAI

        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is not set; cannot generate embeddings.")
        self._client = OpenAI(api_key=api_key)
        self.name = model
        self._batch = batch_size

    def embed(self, texts: list[str]) -> list[list[float]]:
        out: list[list[float]] = []
        for i in range(0, len(texts), self._batch):
            batch = [t.replace("\n", " ") or " " for t in texts[i : i + self._batch]]
            resp = self._client.embeddings.create(model=self.name, input=batch)
            out.extend(d.embedding for d in resp.data)
        return out


class HashEmbedder:
    """Deterministic hashed bag-of-words (unigrams+bigrams). Lexical only: it
    matches shared words, not meaning. Never use for quality evaluation."""

    name = "hash-lexical"

    def __init__(self, dim: int = 512):
        self.dim = dim

    def _vec(self, text: str) -> list[float]:
        words = re.findall(r"[a-z0-9]+", text.lower())
        feats = words + [f"{a}_{b}" for a, b in zip(words, words[1:])]
        v = [0.0] * self.dim
        for f in feats:
            h = int(hashlib.md5(f.encode()).hexdigest(), 16)
            v[h % self.dim] += 1.0
        norm = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / norm for x in v]

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]


def build_embedder(settings: Settings) -> Embedder:
    if settings.embedding_backend == "hash":
        return HashEmbedder()
    return OpenAIEmbedder(settings.openai_api_key, settings.embedding_model)
