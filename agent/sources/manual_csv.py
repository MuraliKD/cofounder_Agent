import os

from ._people import PRIVATE, first, guess_skills, person_id, read_rows, split_list
from .base import Source


class ManualCsvSource(Source):
    """A sheet you keep by hand. Columns: name, linkedin, profile_url, headline, skills, location, notes.
    See data/templates/manual_people.csv."""
    name = "manual"
    env_var, default_file = "MANUAL_CSV", "manual.csv"

    def fetch(self) -> list[dict]:
        path = os.getenv(self.env_var, str(PRIVATE / self.default_file))
        if not os.path.exists(path):
            return []
        out = []
        for r in read_rows(path):
            if not r.get("name"):
                continue
            linkedin = first(r, "linkedin")
            headline = r.get("headline", "")
            out.append({
                "id": person_id(self.name, r["name"], linkedin, other_key=r.get("profile_url", "")),
                "name": r["name"],
                "headline": headline,
                "skills": split_list(r.get("skills", "")) or guess_skills(headline, r.get("notes", "")),
                "location": r.get("location", ""),
                "source": self.name,
                "url": r.get("profile_url") or linkedin,
                "notes": r.get("notes", ""),
            })
        return out


class YcCofounderMatchingSource(ManualCsvSource):
    """YC Co-Founder Matching has no API or export, and YC's terms forbid scraping, so this reads a sheet you
    fill in from profiles you viewed or matched with (data/private/yc_cfm.csv, or YC_CFM_CSV)."""
    name = "yc_cfm"
    env_var, default_file = "YC_CFM_CSV", "yc_cfm.csv"


class BoardySource(ManualCsvSource):
    """Intros from Boardy. One row per intro, copied from the intro email (data/private/boardy.csv, or BOARDY_CSV)."""
    name = "boardy"
    env_var, default_file = "BOARDY_CSV", "boardy.csv"
