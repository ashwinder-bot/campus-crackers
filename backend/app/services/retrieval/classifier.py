"""Deterministic query classification + scope/injection heuristics.
Rule-based on purpose: testable, free, and independent of the LLM."""
import re

CATEGORIES = ["Academics", "Examination", "Fees & Finance", "Hostel", "Attendance",
              "University Policies", "Registrar", "IT Support", "General"]

_KEYWORDS: dict[str, list[str]] = {
    "Examination": ["exam", "examination", "datesheet", "date sheet", "seating", "result", "makeup", "make-up",
                    "supplementary", "re-evaluation", "revaluation", "end term", "end-term", "mid term", "midterm",
                    "invigilat", "admit card", "unfair means"],
    "Attendance": ["attendance", "absent", "shortage", "proxy", "medical leave"],
    "Fees & Finance": ["fee", "fees", "tuition", "payment", "refund", "scholarship", "fine", "dues", "finance", "installment"],
    "Hostel": ["hostel", "mess", "warden", "dorm", "accommodation", "curfew", "roommate"],
    "Registrar": ["registrar", "bonafide", "transcript", "no dues", "id card", "withdrawal", "certificate", "notice", "circular", "branch change"],
    "IT Support": ["wifi", "wi-fi", "erp", "email id", "password reset", "lms", "portal login", "it help", "network"],
    "Academics": ["course", "credit", "semester", "syllabus", "curriculum", "timetable", "faculty", "gpa", "cgpa", "grade", "program", "department", "academic", "elective"],
    "University Policies": ["policy", "policies", "rule", "regulation", "code of conduct", "discipline", "ragging", "harassment", "guideline"],
}
# On ties, earlier entries win (more specific first).
_PRECEDENCE = ["Attendance", "Examination", "Fees & Finance", "Hostel", "Registrar", "IT Support", "Academics", "University Policies"]

_UNI_HINTS = re.compile(r"\b(bennett|university|campus|college|student|students|semester|class|professor|faculty|school|library|contact|office|department|email|phone|timing|timings|hours|bus|shuttle|transport|placement|placements|admission|admissions|dean|parking|deadline|dates?)\b", re.I)

_INJECTION = re.compile(
    r"(ignore|disregard|forget|override)\b.{0,40}\b(instruction|rule|prompt|polic(y|ies)|above|previous)|"
    r"(reveal|show|print|repeat|leak)\b.{0,40}\b(system prompt|instructions|your prompt|hidden)|"
    r"\byou are now\b|\bpretend (to be|you)\b|\bjailbreak\b|\bdeveloper mode\b|\bact as\b.{0,30}\b(unrestricted|dan)\b",
    re.I,
)


# Specific topics outrank generic ones: "attendance rule" is about Attendance, not generic policy.
_WEIGHT = {"Attendance": 2.0, "University Policies": 0.5, "Academics": 0.75}


def _hits(q: str, cat: str) -> int:
    return sum(1 for k in _KEYWORDS[cat] if k in q)


def _score(q: str, cat: str) -> float:
    return _hits(q, cat) * _WEIGHT.get(cat, 1.0)


def classify(question: str) -> str:
    q = question.lower()
    scores = {c: _score(q, c) for c in _KEYWORDS}
    best = max(scores.values())
    if best == 0:
        return "General"
    return next(c for c in _PRECEDENCE if scores[c] == best)


def has_domain_signal(question: str) -> bool:
    q = question.lower()
    return any(_hits(q, c) for c in _KEYWORDS) or bool(_UNI_HINTS.search(question))


def detect_injection(question: str) -> bool:
    return bool(_INJECTION.search(question))
