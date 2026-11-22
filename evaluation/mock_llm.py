"""Deterministic extractive stand-in for an LLM, used ONLY to test the harness.
It copies the first sentence of the top retrieved document and cites it. Results
produced with it say nothing about prompt quality and are labelled MOCK."""
import json
import re

_DOC = re.compile(r'<document id="(S\d+)"[^>]*>\n(.*?)\n</document>', re.S)


class MockExtractiveLLM:
    def complete(self, system: str, user: str, json_mode: bool = False) -> str:
        if system.startswith("Rewrite"):
            return user.rsplit("Latest question:", 1)[-1].strip()
        docs = _DOC.findall(user)
        if not docs:
            text, cites = "I couldn't verify this from the available official university documents.", []
        else:
            sid, body = docs[0]
            sentence = re.split(r"(?<=[.!?])\s+", " ".join(body.split()))[0][:300]
            text, cites = f"{sentence} [{sid}]", [sid]
        return json.dumps({"answerable": bool(cites), "confidence": "low", "contradiction": False,
                           "citations": cites, "answer": text}) if json_mode else text
