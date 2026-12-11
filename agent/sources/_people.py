"""Shared helpers for the live sources: stable ids, CSV reading, and a light skill guess from job titles."""
import csv
import os
import re
from pathlib import Path

from ..config import DATA

# Real people's data lives here and is git-ignored. Never commit it.
PRIVATE = Path(os.getenv("PRIVATE_DATA_DIR", str(DATA / "private")))

# Keyword -> skill, tuned to the skills in data/minime.json. Only a first guess: the scorer reads the headline too.
SKILL_HINTS = {
    "machine learning": ["machine learning", " ml ", "ml engineer", "data scien", "deep learning", "research scientist", "ai engineer"],
    "llm agents": ["llm", "agent", "genai", "gen ai", "generative", "nlp", "ai "],
    "python": ["python", "backend", "software engineer", "swe"],
    "mobile": ["mobile", "ios", "android", "swift", "kotlin", "react native"],
    "product design": ["design", "ux", "ui "],
    "go-to-market": ["go-to-market", "gtm", "sales", "business development", "partnerships", "revenue"],
    "b2c growth": ["growth", "marketing", "consumer", "b2c", "community"],
    "fundraising": ["founder", "ceo", "venture", "investor", "fundrais", "vc "],
    "startup experience": ["founder", "startup", "stealth", "early-stage", "first employee"],
}


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")


def linkedin_slug(url: str) -> str:
    m = re.search(r"linkedin\.com/in/([^/?#]+)", url or "", re.I)
    return slug(m.group(1)) if m else ""


def person_id(source: str, name: str, linkedin_url: str = "", other_key: str = "") -> str:
    """Same LinkedIn profile => same id in every source, so the graph merges one person found twice."""
    li = linkedin_slug(linkedin_url)
    if li:
        return f"li:{li}"
    return f"{source}:{slug(other_key or name)}"


def guess_skills(*texts: str) -> list[str]:
    t = f" {' '.join(x for x in texts if x).lower()} "
    return [skill for skill, hints in SKILL_HINTS.items() if any(h in t for h in hints)]


def split_list(value: str) -> list[str]:
    return [s.strip().lower() for s in re.split(r"[;,|]", value or "") if s.strip()]


def read_rows(path: Path, header_starts: str | None = None) -> list[dict]:
    """CSV rows with lower-cased, trimmed keys. header_starts skips preamble lines (LinkedIn adds notes on top)."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        lines = f.read().splitlines()
    if header_starts:
        start = next((i for i, l in enumerate(lines) if l.lower().startswith(header_starts.lower())), None)
        if start is None:
            raise ValueError(f"{path}: no header row starting with {header_starts!r}")
        lines = lines[start:]
    return [{(k or "").strip().lower(): (v or "").strip() for k, v in row.items() if k}
            for row in csv.DictReader(lines)]


def first(row: dict, *needles: str) -> str:
    """Value of the first non-empty column whose name contains any needle (for host CSVs with custom questions)."""
    for needle in needles:
        for k, v in row.items():
            if needle in k and v:
                return v
    return ""
