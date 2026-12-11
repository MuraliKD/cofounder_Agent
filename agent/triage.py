"""Big-pool triage: rate thousands of LinkedIn connections cheaply, 50 per checkpointed step.
Claude Haiku rates a whole batch of titles in one call; heuristic keyword score without a key."""
import json
import os
import re

from .profile import SKILL_WORDS
from .sources.csv_source import CsvSource

_POOL = None


def pool() -> list[dict]:
    global _POOL
    if _POOL is None:
        os.environ.setdefault("CSV_KEYWORDS", "")
        saved = os.environ.pop("CSV_KEYWORDS", None), os.environ.pop("CSV_MAX", None)
        _POOL = CsvSource().fetch()  # every row, unfiltered
        for k, v in zip(("CSV_KEYWORDS", "CSV_MAX"), saved):
            if v is not None:
                os.environ[k] = v
        limit = int(os.getenv("TRIAGE_LIMIT", "0") or 0)  # fast mode for videos
        if limit:
            _POOL = _POOL[:limit]
    return _POOL


def rate_batch(rows: list[dict], startup: dict) -> tuple[list[int], int]:
    if os.getenv("ANTHROPIC_API_KEY") and os.getenv("MOCK_LLM") != "1":
        try:
            return _claude(rows, startup)
        except Exception as e:
            print(f"      (batch rating fell back to heuristic: {e})", flush=True)
    needs = [n.lower() for n in startup["needs"]] + ["founder", "cto", "ceo", "head of", "ai", "ml", "engineer"]
    return [min(10, sum(3 for n in needs if re.search(rf"\b{re.escape(n)}\b", r["headline"].lower())))
            for r in rows], 0


def _claude(rows, startup):
    import anthropic

    listing = "\n".join(f"{i}. {r['headline'][:120]}" for i, r in enumerate(rows))
    msg = anthropic.Anthropic().messages.create(
        model=os.getenv("EXTRACT_MODEL", "claude-haiku-5-5"), max_tokens=1024,
        messages=[{"role": "user", "content":
                   f"Startup: {startup['startup']} - {startup['pitch']}\nFounder needs: {', '.join(startup['needs'])}\n"
                   f"Rate each person's job title 0-10 as a potential cofounder for this startup.\n{listing}\n\n"
                   f"Reply with ONLY a JSON array of {len(rows)} integers, in order."}])
    text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
    scores = json.loads(re.search(r"\[.*\]", text, re.S).group(0))
    scores = [int(s) for s in scores][: len(rows)] + [0] * max(0, len(rows) - len(scores))
    return scores, msg.usage.input_tokens + msg.usage.output_tokens
