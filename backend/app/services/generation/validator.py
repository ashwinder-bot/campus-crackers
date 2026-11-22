"""Post-generation checks that do NOT trust the LLM: citation ids must map to
retrieved chunks, and every number in the answer must occur in the context."""
import re
from dataclasses import dataclass, field

_MARKER = re.compile(r"\[S(\d+)\]")
_URL = re.compile(r"https?://\S+")
_LIST_NUM = re.compile(r"(?m)^\s*\d+[.)]\s+")
_COMMA_NUM = re.compile(r"(?<=\d),(?=\d)")
_DIGITS = re.compile(r"\d+")
_UNVERIFIED = re.compile(
    r"(couldn'?t|could not|cannot|can'?t|unable to|not able to|was not able to)\s+(be\s+)?(verify|confirm|find)|"
    r"not (found|available|mentioned|specified) in the (available|supplied|provided|retrieved)|"
    r"no (official )?(information|document)s? (was |were )?(found|available)",
    re.I,
)


@dataclass
class Validation:
    cited_ids: list[str] = field(default_factory=list)
    invalid_ids: list[str] = field(default_factory=list)
    unsupported_numbers: list[str] = field(default_factory=list)
    says_unverified: bool = False

    @property
    def numbers_ok(self) -> bool:
        return not self.unsupported_numbers

    @property
    def has_valid_citation(self) -> bool:
        return bool(self.cited_ids)


def cited_markers(text: str) -> list[str]:
    seen: list[str] = []
    for m in _MARKER.finditer(text):
        sid = f"S{m.group(1)}"
        if sid not in seen:
            seen.append(sid)
    return seen


def numbers_in(text: str) -> set[int]:
    text = _MARKER.sub(" ", text)
    text = _URL.sub(" ", text)
    text = _LIST_NUM.sub(" ", text)
    text = _COMMA_NUM.sub("", text)
    return {int(d) for d in _DIGITS.findall(text)}


def validate_answer(answer: str, declared: list[str] | None, valid_ids: set[str], context_text: str) -> Validation:
    found = cited_markers(answer) + [s for s in (declared or []) if s not in cited_markers(answer)]
    v = Validation()
    v.cited_ids = [s for s in found if s in valid_ids]
    v.invalid_ids = [s for s in found if s not in valid_ids]
    ctx_nums = numbers_in(context_text)
    v.unsupported_numbers = sorted({str(n) for n in numbers_in(answer) - ctx_nums}, key=int)
    v.says_unverified = bool(_UNVERIFIED.search(answer))
    return v


def strip_invalid_markers(text: str, valid_ids: set[str]) -> str:
    return _MARKER.sub(lambda m: m.group(0) if f"S{m.group(1)}" in valid_ids else "", text)


_PCT = re.compile(r"(\d{1,3}(?:\.\d+)?)\s*%")
_STOP = {"what", "which", "where", "when", "does", "about", "there", "their", "should", "would", "could", "university", "bennett", "policy", "minimum"}


def detect_conflict(question: str, chunks) -> list[str]:
    """Heuristic: sentences mentioning a question keyword give different percentages in different documents."""
    kws = {w for w in re.findall(r"[a-z]{5,}", question.lower()) if w not in _STOP}
    by_doc: dict[object, set[str]] = {}
    for c in chunks:
        for sent in re.split(r"(?<=[.!?])\s+|\n", c.text):
            if any(k in sent.lower() for k in kws):
                for p in _PCT.findall(sent):
                    by_doc.setdefault(c.metadata.get("doc_id", c.id), set()).add(p)
    if len(by_doc) >= 2:
        union = set().union(*by_doc.values())
        if len(union) > 1 and not set.intersection(*by_doc.values()):
            return sorted(union)
    return []
