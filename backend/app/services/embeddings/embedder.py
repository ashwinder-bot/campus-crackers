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
    def __init__(self, api_key: str, model: str, batch_size: int = 100, base_url: str | None = None,
                 key_name: str = "OPENAI_API_KEY"):
        from openai import OpenAI

        if not api_key:
            raise RuntimeError(f"{key_name} is not set; cannot generate embeddings.")
        self._client = OpenAI(api_key=api_key, base_url=base_url, max_retries=6, timeout=45)
        self.name = model
        self._batch = batch_size

    def embed(self, texts: list[str]) -> list[list[float]]:
        out: list[list[float]] = []
        for i in range(0, len(texts), self._batch):
            batch = [t.replace("\n", " ") or " " for t in texts[i : i + self._batch]]
            resp = self._client.embeddings.create(model=self.name, input=batch)
            out.extend(d.embedding for d in resp.data)
        return out


_STOPWORDS = frozenset("""a an the and or but if of to in on at by for with from as is are was were be been am do does did
can could will would should may might must i me my we our you your he she it its they them their this that these those there
here what which who whom whose when where why how not no yes so than then too very just about into over under again also any some
find get have has had""".split())


def _stem(w: str) -> str:
    """Very light plural stemming so 'fee' and 'fees' (or 'policies' and 'policy') match."""
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 3 and w.endswith("es") and w[-3] in "sxz":
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


class HashEmbedder:
    """Deterministic hashed bag-of-words (unigrams+bigrams) with stop-word removal and light plural stemming.
    Lexical only: it matches shared words, not meaning. Never use for quality evaluation of a real system."""

    name = "hash-lexical"

    def __init__(self, dim: int = 512):
        self.dim = dim

    def _vec(self, text: str) -> list[float]:
        words = [_stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in _STOPWORDS]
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
    return OpenAIEmbedder(settings.api_key, settings.embed_model, base_url=settings.base_url, key_name=settings.key_env_name)
