import json
import os
import urllib.parse
import urllib.request
from pathlib import Path

from ._people import PRIVATE, first, guess_skills, person_id, read_rows, slug, split_list
from .base import Source

API = "https://public-api.luma.com/v1/events/guests/list"


class LumaSource(Source):
    """People from Luma events, two ways, both within Luma's terms (no scraping):

    1. Guest-list CSVs in data/private/luma/ (or LUMA_GUESTS_DIR). One file per event, named after the
       event (e.g. sf-2pgv.csv). Either a host's "Download guest CSV" export shared with you, or a sheet you
       filled in yourself from people you met (columns: name, linkedin, headline/title, company, skills, notes).
    2. The Luma API, only for events on a calendar you manage (needs Luma Plus):
       LUMA_API_KEY=...  LUMA_EVENT_IDS=evt-abc,evt-def
    Only approved guests are kept.
    """
    name = "luma"

    def fetch(self) -> list[dict]:
        people = []
        folder = Path(os.getenv("LUMA_GUESTS_DIR", str(PRIVATE / "luma")))
        for path in sorted(folder.glob("*.csv")) if folder.exists() else []:
            people += [self._from_row(r, path.stem) for r in read_rows(path)]
        if os.getenv("LUMA_API_KEY") and os.getenv("LUMA_EVENT_IDS"):
            for event_id in split_list(os.getenv("LUMA_EVENT_IDS")):
                people += [self._from_row(g, event_id) for g in self._api_guests(event_id)]
        return [p for p in people if p]

    def _from_row(self, r: dict, event: str) -> dict | None:
        status = r.get("approval_status", "approved")
        if status and status != "approved":
            return None
        name = r.get("name") or r.get("user_name") or \
            f"{r.get('first_name', r.get('user_first_name', ''))} {r.get('last_name', r.get('user_last_name', ''))}".strip()
        if not name:
            return None
        linkedin = first(r, "linkedin")
        title = first(r, "headline", "title", "role", "position", "what do you do")
        company = first(r, "company", "organization", "startup")
        headline = f"{title} at {company}" if title and company else (title or company)
        skills = split_list(r.get("skills", "")) or guess_skills(headline, first(r, "notes", "about", "bio"))
        return {
            "id": person_id("luma", name, linkedin, other_key=f"{event}-{name}"),
            "name": name,
            "headline": headline,
            "skills": skills,
            "location": r.get("location", ""),
            "source": f"luma:{slug(event)}",
            "url": linkedin,
        }

    def _api_guests(self, event_id: str) -> list[dict]:
        guests, cursor = [], None
        while True:
            q = {"event_id": event_id, "approval_status": "approved", "pagination_limit": "100"}
            if cursor:
                q["pagination_cursor"] = cursor
            req = urllib.request.Request(f"{API}?{urllib.parse.urlencode(q)}",
                                         headers={"x-luma-api-key": os.environ["LUMA_API_KEY"],
                                                  "accept": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                page = json.load(resp)
            for g in page.get("entries", []):
                row = {k: v for k, v in g.items() if isinstance(v, str)}
                # Registration questions (LinkedIn, company, role...) become columns named by their label.
                for a in g.get("registration_answers") or []:
                    label = str(a.get("label") or a.get("question_id") or "").lower()
                    if label and a.get("answer") is not None:
                        row[label] = str(a["answer"])
                guests.append(row)
            if not page.get("has_more") or not page.get("next_cursor"):
                return guests
            cursor = page["next_cursor"]
