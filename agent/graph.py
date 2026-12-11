"""Relate by Neo4j: embedded graph DB. Every write is a MERGE, so re-running a step is harmless."""
from concurrent.futures import ThreadPoolExecutor

import relate

from .config import GRAPH_PATH

# Relate connections are thread-affine, and Dapr runs activities on worker threads.
# So every graph call goes through ONE dedicated thread that owns the connection.
_graph_thread = ThreadPoolExecutor(max_workers=1, thread_name_prefix="relate")
_db = None


def _execute(cypher: str, params: dict) -> list[dict]:
    global _db
    if _db is None:
        _db = relate.connect(GRAPH_PATH)  # autocommit; WAL is fsync'd, survives kill -9
    return list(_db.execute(cypher, params))


def run(cypher: str, params: dict | None = None) -> list[dict]:
    return _graph_thread.submit(_execute, cypher, params or {}).result()


def save_startup(profile: dict) -> None:
    run("MERGE (s:Startup {name: $name}) SET s.pitch = $pitch", {"name": profile["startup"], "pitch": profile["pitch"]})
    for skill in profile["needs"]:
        run("MERGE (k:Skill {name: $skill})", {"skill": skill})
        run("MATCH (s:Startup {name: $name}), (k:Skill {name: $skill}) MERGE (s)-[:NEEDS]->(k)",
            {"name": profile["startup"], "skill": skill})


def save_candidate(c: dict) -> None:
    run("""MERGE (p:Candidate {id: $id})
           SET p.name = $name, p.headline = $headline, p.location = $location,
               p.score = $score, p.reason = $reason, p.url = $url,
               p.verdict = $verdict, p.profile = $profile""",
        {k: c.get(k) or "" for k in ("id", "name", "headline", "location", "reason", "url", "verdict", "profile")} | {"score": c.get("score", 0)})
    run("MERGE (src:Source {name: $source})", {"source": c["source"]})
    run("MATCH (p:Candidate {id: $id}), (src:Source {name: $source}) MERGE (p)-[:FOUND_VIA]->(src)",
        {"id": c["id"], "source": c["source"]})
    for skill in c["skills"]:
        run("MERGE (k:Skill {name: $skill})", {"skill": skill})
        run("MATCH (p:Candidate {id: $id}), (k:Skill {name: $skill}) MERGE (p)-[:HAS_SKILL]->(k)",
            {"id": c["id"], "skill": skill})


def save_shortlist(startup: str, ranked: list[dict]) -> None:
    for rank, c in enumerate(ranked, start=1):
        run("""MATCH (s:Startup {name: $startup}), (p:Candidate {id: $id})
               MERGE (s)-[r:SHORTLISTED]->(p) SET r.rank = $rank""",
            {"startup": startup, "id": c["id"], "rank": rank})


def summary() -> dict:
    def count(q):
        return run(q)[0]["c"]
    return {
        "candidates": count("MATCH (p:Candidate) RETURN count(p) AS c"),
        "skills": count("MATCH (k:Skill) RETURN count(k) AS c"),
        "has_skill_edges": count("MATCH (:Candidate)-[r:HAS_SKILL]->(:Skill) RETURN count(r) AS c"),
        "shortlisted": count("MATCH (:Startup)-[r:SHORTLISTED]->(:Candidate) RETURN count(r) AS c"),
    }


def close() -> None:
    """Close the connection on the thread that owns it (call once at exit)."""
    def _close():
        global _db
        if _db is not None:
            _db.close()
            _db = None
    _graph_thread.submit(_close).result()
