"""Turn a raw live page (HN post, GitHub profile) into a structured profile.
Uses Claude when ANTHROPIC_API_KEY is set; otherwise a keyword heuristic."""
import json
import os
import re

SKILL_WORDS = ["machine learning", "llm", "agents", "ai", "python", "typescript", "react", "ios", "android",
               "mobile", "swift", "go", "rust", "kubernetes", "data engineering", "growth", "marketing", "sales",
               "go-to-market", "product", "design", "fundraising", "founder", "backend", "frontend", "full-stack",
               "devops", "security", "infra", "startup"]


def extract_profile(raw: str, base: dict) -> dict:
    if os.getenv("ANTHROPIC_API_KEY") and os.getenv("MOCK_LLM") != "1":
        try:
            return _claude(raw)
        except Exception as e:  # never let enrichment kill the run; activity retry handles transient errors
            print(f"      (claude extraction failed: {e}; using heuristic)", flush=True)
    t = raw.lower()
    loc = re.search(r"location:\s*([^\n|]+)", raw, re.I)
    first = next((l.strip() for l in raw.splitlines() if l.strip()), "")[:120]
    return {"headline": first, "skills": [w for w in SKILL_WORDS if re.search(rf"\b{re.escape(w)}\b", t)][:8],
            "location": loc.group(1).strip()[:60] if loc else "", "tokens": 0}


def _claude(raw: str) -> dict:
    import anthropic

    msg = anthropic.Anthropic().messages.create(
        model=os.getenv("EXTRACT_MODEL", "claude-haiku-5-5"), max_tokens=1024,
        messages=[{"role": "user", "content":
                   "Extract a cofounder-candidate profile from this public post/profile. Reply with ONLY JSON: "
                   '{"headline": "<role and focus, max 12 words>", "skills": ["<up to 8 lowercase skills>"], '
                   '"location": "<city or remote or empty>"}\n\n' + raw[:4000]}])
    # newer models can return a thinking block before the text block
    text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
    data = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
    return {"headline": str(data.get("headline", ""))[:120], "skills": [str(s).lower() for s in data.get("skills", [])][:8],
            "location": str(data.get("location", ""))[:60],
            "tokens": msg.usage.input_tokens + msg.usage.output_tokens}
