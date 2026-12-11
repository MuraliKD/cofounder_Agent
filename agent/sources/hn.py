"""Live: Hacker News "Who wants to be hired?" + "looking for a cofounder" comments (Algolia HN API, no key)."""
import html
import os
import re
import time
import urllib.parse

from ..profile import extract_profile
from .base import Source
from .web import get_json

API = "https://hn.algolia.com/api/v1"


def _text(h: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", " ", (h or "").replace("<p>", "\n"))).strip()


class HackerNewsSource(Source):
    name = "hn"

    def fetch(self) -> list[dict]:
        want = int(os.getenv("HN_MAX", "8"))
        keywords = [k.lower() for k in os.getenv(
            "HN_KEYWORDS", "founder,cofounder,co-founder,startup,llm,ai,machine learning,growth,mobile").split(",")]
        out = []
        # 1) newest "Ask HN: Who wants to be hired?" thread, top-level comments = people looking for work
        story = get_json(f"{API}/search_by_date?tags=story,author_whoishiring&query="
                         + urllib.parse.quote("Who wants to be hired") + "&hitsPerPage=1")["hits"][0]
        thread = get_json(f"{API}/items/{story['objectID']}")
        posts = []
        for c in thread.get("children", []):
            t = _text(c.get("text")).lower()
            hits = sum(k in t for k in keywords)
            if c.get("author") and hits and "hiring" not in t[:200]:
                posts.append((hits, c))
        posts.sort(key=lambda x: -x[0])
        for _, c in posts[: max(1, want // 2)]:
            out.append({"id": f"hn:{c['id']}", "name": c["author"], "headline": "", "skills": [], "location": "",
                        "source": "hn-who-wants-to-be-hired", "url": f"https://news.ycombinator.com/item?id={c['id']}"})
        # 2) recent comments by people looking for a cofounder
        since = int(time.time()) - 365 * 86400
        res = get_json(f"{API}/search_by_date?tags=comment&query=" + urllib.parse.quote("looking for a cofounder")
                       + f"&numericFilters=created_at_i>{since}&hitsPerPage=30")
        for h in res["hits"]:
            if len(out) >= want:
                break
            t = _text(h.get("comment_text")).lower()
            if any(w in t for w in ("we're hiring", "we are hiring", "is hiring", "job opening")):
                continue  # skip job ads; we want people
            if h.get("author") and f"hn:{h['objectID']}" not in {c["id"] for c in out}:
                out.append({"id": f"hn:{h['objectID']}", "name": h["author"], "headline": "", "skills": [],
                            "location": "", "source": "hn-cofounder-search",
                            "url": f"https://news.ycombinator.com/item?id={h['objectID']}"})
        return out

    def enrich(self, c: dict) -> dict:
        item = get_json(f"{API}/items/{c['id'].split(':', 1)[1]}")  # live fetch of the full post
        raw = _text(item.get("text"))
        return {**c, **extract_profile(raw, c), "raw": raw[:1500]}
