"""Fetch the real Bennett pages used by the evaluation and store text snapshots.
Snapshots make the evaluation reproducible (the live site changes). Individual
staff names and e-mail addresses are redacted: they are not needed for any test."""
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.core.config import get_settings  # noqa: E402
from app.services.ingestion import loaders  # noqa: E402
from app.services.ingestion.cleaning import clean_text  # noqa: E402

PAGES = {
    "real_examination_department.txt": "https://www.bennett.edu.in/examination-department/",
    "real_registrar_office.txt": "https://www.bennett.edu.in/notices-registrar-office/",
}
OUT = Path(__file__).parent / "corpus"
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
PERSON = re.compile(r"(?m)^(Mr|Ms|Mrs|Dr)\.? [A-Z][a-z]+( [A-Z][a-z]+)+$")

for name, url in PAGES.items():
    data, _ = loaders.fetch(url, get_settings().allowed_hosts)
    page = loaders.parse_html(data.decode("utf-8", "replace"), url)
    text = PERSON.sub("[name redacted]", EMAIL.sub("[email redacted]", clean_text(page.text)))
    header = f"[SNAPSHOT of {url} fetched {date.today()}; staff names and e-mail addresses redacted]\n\n"
    (OUT / name).write_text(header + text, encoding="utf-8")
    print(name, len(text), "chars")
