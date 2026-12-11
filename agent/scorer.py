"""Scores how well a candidate fits MiniMe. Uses a CrewAI agent if an LLM key is set, else a heuristic."""
import json
import re

from .config import LLM_MODEL, USE_LLM


def score(candidate: dict, startup: dict) -> dict:
    if USE_LLM:
        return _crewai_score(candidate, startup)
    return _heuristic_score(candidate, startup)


def _heuristic_score(c: dict, s: dict) -> dict:
    skills = set(c["skills"])
    need_hits = skills & set(s["needs"])
    nice_hits = {n for n in s["nice_to_have"] if n in skills or n in c["location"].lower()}
    value = min(100, 20 * len(need_hits) + 8 * len(nice_hits))
    return {"score": value, "reason": f"mock: covers {sorted(need_hits) or 'none'} of MiniMe's needs",
            "tokens": 0}


def _crewai_score(c: dict, s: dict) -> dict:
    from crewai import Agent, Crew, Task

    scout = Agent(
        role="Cofounder Scout",
        goal=f"Judge how well a candidate complements the founder of {s['startup']}",
        backstory="You are a pragmatic startup advisor who has matched dozens of cofounding teams.",
        llm=LLM_MODEL,
        verbose=False,
    )
    task = Task(
        description=(
            f"Startup: {s['startup']} - {s['pitch']}\n"
            f"Skills the founder needs: {', '.join(s['needs'])}\n"
            f"Nice to have: {', '.join(s['nice_to_have'])}\n\n"
            f"Candidate: {json.dumps(c)}\n\n"
            'Reply with ONLY JSON: {"score": <0-100>, "reason": "<one sentence>"}'
        ),
        expected_output='JSON like {"score": 72, "reason": "..."}',
        agent=scout,
    )
    out = Crew(agents=[scout], tasks=[task], verbose=False).kickoff()
    text = str(out.raw)
    m = re.search(r"\{.*\}", text, re.S)
    data = json.loads(m.group(0)) if m else {"score": 0, "reason": text[:200]}
    usage = getattr(out, "token_usage", None)
    return {"score": int(data.get("score", 0)), "reason": str(data.get("reason", "")),
            "tokens": int(getattr(usage, "total_tokens", 0) or 0)}
