"""The durable workflow. Dapr checkpoints the result of every activity, so after a crash
the workflow replays from history and continues at the first step that had not finished.

Rules that make this safe:
  * Workflow code must be deterministic (no I/O, random, or clock): all real work lives in activities.
  * Activities may run more than once (at-least-once), so every write is idempotent (graph MERGE).
"""
import json
import os
import time
from datetime import datetime, timezone

import dapr.ext.workflow as wf

from . import graph, scorer, sources
from .config import RUN_LOG, STEP_DELAY, startup_profile
from .tracing import tracer, workflow_trace

wfr = wf.WorkflowRuntime()


def _log(step: str, key: str, **extra) -> None:
    """Append-only log of every activity execution, used to prove no work was repeated."""
    entry = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "pid": os.getpid(),
             "step": step, "key": key, **extra}
    with open(RUN_LOG, "a") as f:
        f.write(json.dumps(entry) + "\n")
    print(f"  [pid {os.getpid()}] {step:<14} {key} {extra if extra else ''}", flush=True)


# ----------------------------------------------------------------------------- workflow
@wfr.workflow(name="cofounder_search")
def cofounder_search(ctx: wf.DaprWorkflowContext, _input: dict):
    startup = yield ctx.call_activity(setup_graph)
    found = yield ctx.call_activity(find_candidates)  # list of candidates, stored in workflow history

    scored = []
    for i, cand in enumerate(found, start=1):
        cid = cand["id"]
        profile = yield ctx.call_activity(enrich_profile, input=cand)
        result = yield ctx.call_activity(score_fit, input={"candidate": profile, "startup": startup})
        profile.update(result)
        yield ctx.call_activity(save_to_graph, input=profile)
        scored.append({"id": cid, "name": profile["name"], "score": profile["score"],
                       "headline": profile.get("headline", ""), "reason": profile.get("reason", "")})
        ctx.set_custom_status(json.dumps({"processed": i, "total": len(found), "last": profile["name"]}))

    shortlist = yield ctx.call_activity(build_shortlist, input={"startup": startup["startup"], "scored": scored})
    return shortlist


# ----------------------------------------------------------------------------- activities
def _step(name: str, key: str):
    """Span for Nasiko + a pause so humans can watch (and kill) the run."""
    time.sleep(STEP_DELAY)
    return tracer.start_as_current_span(name, context=workflow_trace,
                                        attributes={"step.key": key, "process.pid": os.getpid()})


@wfr.activity(name="setup_graph")
def setup_graph(ctx, _=None) -> dict:
    with _step("setup_graph", "MiniMe"):
        s = startup_profile()
        graph.save_startup(s)
        _log("setup_graph", s["startup"])
        return s


@wfr.activity(name="find_candidates")
def find_candidates(ctx, _=None) -> list[dict]:
    with _step("find_candidates", "all"):
        # Pluggable: see agent/sources/__init__.py. CANDIDATE_SOURCES=mock,csv,...
        found, seen = [], set()
        for src in sources.enabled():
            for c in src.fetch():
                if c["id"] not in seen:
                    seen.add(c["id"])
                    c.setdefault("source", src.name)
                    c["source_adapter"] = src.name
                    found.append(c)
        limit = int(os.getenv("MAX_CANDIDATES", "0") or 0)  # keep the demo short on big lists
        if limit:
            found = found[:limit]
        _log("find_candidates", f"{len(found)} found")
        return found


@wfr.activity(name="enrich_profile")
def enrich_profile(ctx, cand: dict) -> dict:
    with _step("enrich_profile", cand["id"]):
        src = sources.by_name(cand.get("source_adapter", "mock"))
        profile = None
        for attempt in range(3):  # live web calls: retry transient errors, then degrade instead of failing the run
            try:
                profile = src.enrich(cand)
                break
            except Exception as e:
                print(f"      (enrich attempt {attempt + 1} failed: {e})", flush=True)
                time.sleep(2 * (attempt + 1))
        if profile is None:
            profile = {**cand, "headline": cand.get("headline") or "(profile unavailable)"}
        _log("enrich_profile", cand["id"], name=profile["name"], tokens=profile.pop("tokens", 0))
        print(f"      -> {profile.get('headline', '')} | skills: {', '.join(profile.get('skills', []))}", flush=True)
        return profile


@wfr.activity(name="score_fit")
def score_fit(ctx, data: dict) -> dict:
    with _step("score_fit", data["candidate"]["id"]) as span:
        r = scorer.score(data["candidate"], data["startup"])
        span.set_attribute("gen_ai.usage.total_tokens", r["tokens"])
        _log("score_fit", data["candidate"]["id"], score=r["score"], tokens=r["tokens"])
        print(f"      -> {data['candidate']['name']}: {r['reason']}", flush=True)
        return r


@wfr.activity(name="save_to_graph")
def save_to_graph(ctx, profile: dict) -> None:
    with _step("save_to_graph", profile["id"]):
        graph.save_candidate(profile)  # MERGE: safe to repeat
        _log("save_to_graph", profile["id"])


@wfr.activity(name="build_shortlist")
def build_shortlist(ctx, data: dict) -> list[dict]:
    with _step("build_shortlist", data["startup"]):
        ranked = sorted(data["scored"], key=lambda c: c["score"], reverse=True)[:5]
        graph.save_shortlist(data["startup"], ranked)
        _log("build_shortlist", data["startup"], top=[c["name"] for c in ranked])
        return ranked
