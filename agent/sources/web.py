"""Tiny HTTP helper for live sources (stdlib only)."""
import json
import os
import urllib.request

UA = "cofounder-agent/0.1 (hackathon demo)"


def get_json(url: str, timeout: float = 20):
    headers = {"User-Agent": UA, "Accept": "application/json"}
    if "api.github.com" in url and os.getenv("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout) as r:
        return json.loads(r.read().decode())
