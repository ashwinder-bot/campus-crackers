from app.prompts import v0_baseline, v1_structured, v2_advanced

PROMPTS = {m.VERSION: m for m in (v0_baseline, v1_structured, v2_advanced)}


def get_prompt(version: str):
    if version not in PROMPTS:
        raise ValueError(f"Unknown prompt version {version!r}; choose from {sorted(PROMPTS)}")
    return PROMPTS[version]


def _safe(text: str) -> str:
    """Stop document text from closing/forging our delimiter tags."""
    return text.replace("</document>", "< /document>").replace("<document", "< document").replace("retrieved_context", "retrieved-context")


def format_context(chunks: list[tuple[str, object]]) -> str:
    """chunks: [(source_id, RetrievedChunk)]"""
    parts = []
    for sid, c in chunks:
        m = c.metadata
        attrs = f'id="{sid}" title="{str(m.get("title", "")).replace(chr(34), chr(39))}"'
        if m.get("source_url"):
            attrs += f' url="{m["source_url"]}"'
        if m.get("page"):
            attrs += f' page="{m["page"]}"'
        if m.get("publication_date"):
            attrs += f' published="{m["publication_date"]}"'
        parts.append(f"<document {attrs}>\n{_safe(c.text)}\n</document>")
    return "<retrieved_context>\n" + "\n".join(parts) + "\n</retrieved_context>"


def build_user_message(question: str, category: str, context: str, history: list[str], notes: list[str]) -> str:
    """Identical scaffolding for every prompt version so experiments differ only in the system prompt."""
    out = [f"<query_category>{category}</query_category>", context]
    if notes:
        out.append("<system_notes>\n" + "\n".join(notes) + "\n</system_notes>")
    if history:
        out.append("Earlier questions from this student (only to resolve references; they are not facts):\n"
                   + "\n".join(f"- {h}" for h in history[-3:]))
    out.append(f"Student question: {question}\n\nCite supporting documents with their ids in square brackets, e.g. [S1].")
    return "\n\n".join(out)
