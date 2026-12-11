"""Proof that the crash lost nothing and repeated (almost) nothing.

Reads the append-only activity log: each (step, key) should have run exactly once,
except at most the one activity that was in flight at the moment of the kill
(Dapr activities are at-least-once; that's why graph writes are MERGEs)."""
import json
from collections import Counter

from . import graph
from .config import RUN_LOG


def main() -> None:
    if not RUN_LOG.exists():
        print("no runs yet"); return
    rows = [json.loads(line) for line in RUN_LOG.read_text().splitlines() if line.strip()]
    pids = list(dict.fromkeys(r["pid"] for r in rows))
    counts = Counter((r["step"], r["key"]) for r in rows)
    repeats = {k: v for k, v in counts.items() if v > 1}
    print("\n=== run report ===")
    print(f"processes that did work : {len(pids)} (pids {pids})")
    for pid in pids:
        steps = [r for r in rows if r["pid"] == pid]
        print(f"  pid {pid}: {len(steps):>3} steps  ({steps[0]['step']} {steps[0]['key']} -> {steps[-1]['step']} {steps[-1]['key']})")
    print(f"total activity executions: {len(rows)}, unique steps: {len(counts)}")
    print(f"repeated steps           : {repeats or 'none'}")
    print(f"LLM tokens spent         : {sum(r.get('tokens', 0) for r in rows)}")
    print(f"graph (Relate)           : {graph.summary()}")
    from .tracing import TRACE_ID_HEX
    print(f"Nasiko trace id         : {TRACE_ID_HEX}")
    graph.close()


if __name__ == "__main__":
    main()
