"""Live: GitHub users matching a search (founders/builders), enriched from their profile + recent repos.
No key needed (60 requests/hour); set GITHUB_TOKEN in .env for more."""
import os
import urllib.parse

from ..profile import extract_profile
from .base import Source
from .web import get_json

API = "https://api.github.com"


class GitHubSource(Source):
    name = "github"

    def fetch(self) -> list[dict]:
        q = os.getenv("GITHUB_QUERY", 'founder in:bio location:"San Francisco" followers:>50')
        n = int(os.getenv("GITHUB_MAX", "6"))
        res = get_json(f"{API}/search/users?q={urllib.parse.quote(q)}&per_page={n}")
        return [{"id": f"gh:{u['login'].lower()}", "name": u["login"], "headline": "", "skills": [],
                 "location": "", "source": "github", "url": u["html_url"]} for u in res["items"]]

    def enrich(self, c: dict) -> dict:
        login = c["id"].split(":", 1)[1]
        u = get_json(f"{API}/users/{login}")                                   # live profile
        repos = get_json(f"{API}/users/{login}/repos?sort=pushed&per_page=6")  # live recent work
        lines = [f"Name: {u.get('name') or login}", f"Bio: {u.get('bio') or ''}", f"Company: {u.get('company') or ''}",
                 f"Location: {u.get('location') or ''}", f"Followers: {u.get('followers')}", "Recent repos:"]
        lines += [f"- {r['name']} ({r.get('language') or '?'}, {r.get('stargazers_count', 0)} stars): "
                  f"{r.get('description') or ''} topics={r.get('topics', [])}" for r in repos if not r.get("fork")]
        raw = "\n".join(lines)
        prof = extract_profile(raw, c)
        return {**c, **prof, "name": u.get("name") or login, "raw": raw[:1500]}
