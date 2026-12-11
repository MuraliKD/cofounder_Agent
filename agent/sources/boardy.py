import csv
import os
import re

from ..config import DATA
from .base import Source


class BoardySource(Source):
    """People Boardy (AI superconnector) suggested, from the "MiniMe cofounder CSV" emails.
    Saved locally as data/private/boardy.csv (git-ignored). Columns: name, linkedin, headline, skills, location, notes."""
    name = "boardy"

    def fetch(self) -> list[dict]:
        path = os.getenv("BOARDY_CSV", str(DATA / "private" / "boardy.csv"))
        out = []
        with open(path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                slug = (r.get("linkedin") or r["name"]).rstrip("/").split("/")[-1].lower()
                out.append({"id": "li:" + re.sub(r"[^a-z0-9-]+", "-", slug), "name": r["name"],
                            "headline": r.get("headline", ""), "location": r.get("location", ""),
                            "skills": [s.strip().lower() for s in r.get("skills", "").split(";") if s.strip()],
                            "source": "boardy", "url": r.get("linkedin", ""), "notes": r.get("notes", "")})
        return out
