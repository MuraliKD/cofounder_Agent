import csv
import os
import re

from ..config import DATA
from ..profile import extract_profile
from .base import Source


class CsvSource(Source):
    """Any CSV of people (a LinkedIn connections export, a Luma guest list, a YC list...).

    Set CANDIDATES_CSV=path (default data/people.csv). Recognised columns (case-insensitive):
    id, name / first name + last name, headline / position / title, company, skills (; or , separated),
    location, url / linkedin url, source.
    """
    name = "csv"

    def fetch(self) -> list[dict]:
        path = os.getenv("CANDIDATES_CSV", str(DATA / "people.csv"))
        out = []
        with open(path, newline="", encoding="utf-8-sig") as f:
            lines = f.read().splitlines()
        # LinkedIn's Connections.csv starts with a few "Notes:" lines before the real header.
        start = next((i for i, l in enumerate(lines) if "name" in l.lower() and "," in l), 0)
        if True:
            for row in csv.DictReader(lines[start:]):
                r = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
                name = r.get("name") or f"{r.get('first name', '')} {r.get('last name', '')}".strip()
                if not name:
                    continue
                url = r.get("url") or r.get("linkedin url") or ""
                key = r.get("id") or url or name
                headline = r.get("headline") or r.get("position") or r.get("title") or ""
                if r.get("company"):
                    headline = f"{headline} at {r['company']}".strip()
                out.append({
                    "id": "csv:" + re.sub(r"[^a-z0-9]+", "-", key.lower()).strip("-"),
                    "name": name,
                    "headline": headline,
                    "skills": [s.strip().lower() for s in re.split(r"[;,]", r.get("skills", "")) if s.strip()],
                    "location": r.get("location", ""),
                    "source": r.get("source") or "csv",
                    "url": url,
                })
        # Big exports (LinkedIn has thousands of rows): keep people whose title matches CSV_KEYWORDS, cap at CSV_MAX.
        kws = [k.strip().lower() for k in os.getenv("CSV_KEYWORDS", "").split(",") if k.strip()]
        if kws:
            out = [c for c in out if any(k in c["headline"].lower() for k in kws)]
        cap = int(os.getenv("CSV_MAX", "0") or 0)
        return out[:cap] if cap else out

    def enrich(self, c: dict) -> dict:
        if c.get("skills"):
            return c
        prof = extract_profile(f"{c['headline']}\nLocation: {c.get('location', '')}", c)  # Claude reads the title
        return {**c, **{k: v for k, v in prof.items() if v or k == "tokens"}, "headline": c["headline"] or prof["headline"]}
