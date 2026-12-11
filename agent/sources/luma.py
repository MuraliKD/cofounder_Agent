"""People from Krishna's Luma Events Tracker (People tab), e.g. everyone at this hackathon.
Local CSV export: data/private/luma.csv (git-ignored), columns: name, website, x, bio, topics, role, luma_id.

Enrichment fetches only public pages that allow it (personal websites). LinkedIn, X and Instagram block
automated fetching and forbid it in their terms, so those links are recorded but never scraped."""
import csv
import html
import os
import re
import urllib.request

from ..config import DATA
from ..profile import extract_profile
from .base import Source
from .web import UA

NO_SCRAPE = ("linkedin.com", "x.com", "twitter.com", "instagram.com", "facebook.com", "tiktok.com")


def _page_text(url: str) -> str:
    if not url.startswith("http"):
        url = "https://" + url
    if any(d in url.lower() for d in NO_SCRAPE):
        return ""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=12) as r:
        raw = r.read(300_000).decode("utf-8", "ignore")
    raw = re.sub(r"(?is)<(script|style|noscript).*?</\1>", " ", raw)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", raw))).strip()[:3000]


class LumaSource(Source):
    name = "luma"

    def fetch(self) -> list[dict]:
        path = os.getenv("LUMA_CSV", str(DATA / "private" / "luma.csv"))
        with open(path, newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        # people with a bio or website first: they give the agent something to read
        rows.sort(key=lambda r: -(bool(r.get("website")) * 2 + bool(r.get("bio"))))
        cap = int(os.getenv("LUMA_MAX", "8") or 0)
        out = []
        for r in rows[:cap] if cap else rows:
            out.append({"id": "luma:" + (r.get("luma_id") or re.sub(r"\W+", "-", r["name"].lower())),
                        "name": r["name"], "headline": r.get("bio", "")[:120], "skills": [], "location": "",
                        "source": "luma-" + (os.getenv("LUMA_LABEL") or "events"),
                        "url": ("https://" + r["website"]) if r.get("website") and not r["website"].startswith("http")
                        else r.get("website", ""),
                        "x": r.get("x", ""), "bio": r.get("bio", ""), "topics": r.get("topics", "")})
        return out

    def enrich(self, c: dict) -> dict:
        page = ""
        if c.get("url"):
            try:
                page = _page_text(c["url"])  # live fetch of their public site
                print(f"      (read {len(page)} chars from {c['url']})", flush=True)
            except Exception as e:
                print(f"      (website not readable: {e})", flush=True)
        raw = f"Luma bio: {c.get('bio', '')}\nEvent topics: {c.get('topics', '')}\nWebsite text: {page}"
        prof = extract_profile(raw, c)
        return {**c, **prof, "headline": prof.get("headline") or c["headline"]}
