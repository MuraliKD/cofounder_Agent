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

from . import graph, scorer, sources, triage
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

    # Optional big-pool triage (TRIAGE=1): every LinkedIn connection, 50 per checkpointed step.
    cfg = yield ctx.call_activity(triage_plan)
    if cfg["rows"]:
        picks = []
        for b in range(cfg["batches"]):
            res = yield ctx.call_activity(triage_batch, input={"batch": b, "size": cfg["size"], "startup": startup})
            picks += res
            ctx.set_custom_status(json.dumps({"phase": "triage", "batch": b + 1, "batches": cfg["batches"],
                                              "rows_rated": min((b + 1) * cfg["size"], cfg["rows"])}))
        picks.sort(key=lambda c: -c["triage"])
        known = {c["id"] for c in found}
        found = [c for c in picks[: cfg["deep"]] if c["id"] not in known] + found

    scored = []
    for i, cand in enumerate(found, start=1):
        cid = cand["id"]
        profile = yield ctx.call_activity(enrich_profile, input=cand)
        result = yield ctx.call_activity(score_fit, input={"candidate": profile, "startup": startup})
        profile.update(result)
        yield ctx.call_activity(save_to_graph, input=profile)
        scored.append({"id": cid, "name": profile["name"], "score": profile["score"],
                       "headline": profile.get("headline", ""), "reason": profile.get("reason", ""),
                       "verdict": profile.get("verdict", "?"), "profile": profile.get("profile", "?")})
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


@wfr.activity(name="triage_plan")
def triage_plan(ctx, _=None) -> dict:
    if os.getenv("TRIAGE") != "1":
        return {"rows": 0}
    n = len(triage.pool())
    size = int(os.getenv("TRIAGE_BATCH", "50"))
    plan = {"rows": n, "size": size, "batches": -(-n // size), "deep": int(os.getenv("TRIAGE_DEEP", "15"))}
    _log("triage_plan", "linkedin", **plan)
    return plan


@wfr.activity(name="triage_batch")
def triage_batch(ctx, data: dict) -> list[dict]:
    b, size = data["batch"], data["size"]
    with tracer.start_as_current_span("triage_batch", context=workflow_trace,
                                      attributes={"step.key": f"batch-{b}", "process.pid": os.getpid()}) as span:
        time.sleep(float(os.getenv("TRIAGE_DELAY", "0.2")))
        rows = triage.pool()[b * size:(b + 1) * size]
        scores, tokens = triage.rate_batch(rows, data["startup"])
        span.set_attribute("gen_ai.usage.total_tokens", tokens)
        keep = [{**r, "source_adapter": "csv", "triage": sc} for r, sc in zip(rows, scores) if sc >= 6]
        keep.sort(key=lambda c: -c["triage"])
        best = keep[0]["headline"][:50] if keep else "-"
        _log("triage_batch", f"batch-{b:03d}", rows=len(rows), kept=len(keep[:3]), tokens=tokens, best=best)
        return keep[:3]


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
        _log("score_fit", data["candidate"]["id"], verdict=r.get("verdict"), profile=r.get("profile"),
             score=r["score"], tokens=r["tokens"], name=data["candidate"].get("name", ""),
             source=data["candidate"].get("source", ""), reason=r.get("reason", "")[:240])
        print(f"      -> {r.get('verdict', '?').upper()} ({r.get('profile', '?')}) {data['candidate']['name']}: {r['reason']}", flush=True)
        return r


@wfr.activity(name="save_to_graph")
def save_to_graph(ctx, profile: dict) -> None:
    with _step("save_to_graph", profile["id"]):
        graph.save_candidate(profile)  # MERGE: safe to repeat
        _log("save_to_graph", profile["id"])


@wfr.activity(name="build_shortlist")
def build_shortlist(ctx, data: dict) -> list[dict]:
    with _step("build_shortlist", data["startup"]):
        ranked = sorted(data["scored"], key=lambda c: (c.get("verdict") == "pass", c["score"]), reverse=True)[:5]
        graph.save_shortlist(data["startup"], ranked)
        _log("build_shortlist", data["startup"], top=[c["name"] for c in ranked])
        return ranked
