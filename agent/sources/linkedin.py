import os

from ._people import PRIVATE, guess_skills, person_id, read_rows
from .base import Source


class LinkedInSource(Source):
    """Your LinkedIn connections, from LinkedIn's own data export (Settings > Data privacy >
    Get a copy of your data > Connections). No scraping, no LinkedIn API.

    LINKEDIN_CONNECTIONS_CSV  path (default data/private/Connections.csv)
    LINKEDIN_KEEP_ALL=1       keep people whose title matches none of MiniMe's skills (default: skip them)
    LINKEDIN_MAX              cap on people passed on, to bound LLM scoring cost (default 150)
    """
    name = "linkedin"

    def fetch(self) -> list[dict]:
        path = os.getenv("LINKEDIN_CONNECTIONS_CSV", str(PRIVATE / "Connections.csv"))
        keep_all = os.getenv("LINKEDIN_KEEP_ALL") == "1"
        cap = int(os.getenv("LINKEDIN_MAX", "150"))
        out = []
        for r in read_rows(path, header_starts="First Name"):
            name = f"{r.get('first name', '')} {r.get('last name', '')}".strip()
            if not name:
                continue
            position, company = r.get("position", ""), r.get("company", "")
            skills = guess_skills(position, company)
            if not skills and not keep_all:
                continue
            out.append({
                "id": person_id("linkedin", name, r.get("url", "")),
                "name": name,
                "headline": f"{position} at {company}" if position and company else (position or company),
                "skills": skills,
                "location": "",  # not in the export
                "source": "linkedin",
                "url": r.get("url", ""),
                "connected_on": r.get("connected on", ""),
            })
        # Most skill matches first, so the cap keeps the most relevant people.
        out.sort(key=lambda c: len(c["skills"]), reverse=True)
        return out[:cap]
