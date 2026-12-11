"""Entry point. Start (or resume) the one workflow instance and wait for it to finish.

Crash anywhere -> run this again -> Dapr resumes the SAME instance from its last checkpoint.
"""
import json
import os
import time

import dapr.ext.workflow as wf

from . import graph
from .config import DATA, LLM_MODEL, USE_LLM, WORKFLOW_ID
from .tracing import OTLP_ENDPOINT, TRACE_ID_HEX
from .workflow import cofounder_search, wfr


def main() -> None:
    print(f"\n=== cofounder agent starting (pid {os.getpid()}, scoring: {'CrewAI ' + LLM_MODEL if USE_LLM else 'mock'}) ===",
          flush=True)
    if OTLP_ENDPOINT:
        print(f"Nasiko trace id: {TRACE_ID_HEX}  (same trace before and after a crash)", flush=True)
    wfr.start()
    time.sleep(1)  # let the worker connect to the sidecar
    client = wf.DaprWorkflowClient()

    state = client.get_workflow_state(WORKFLOW_ID)
    if state is None:
        print(f"No previous run. Scheduling workflow '{WORKFLOW_ID}'.", flush=True)
        client.schedule_new_workflow(workflow=cofounder_search, input={}, instance_id=WORKFLOW_ID)
    else:
        status = state.runtime_status.name
        progress = state.serialized_custom_status or "{}"
        print(f"Found existing workflow '{WORKFLOW_ID}' status={status} progress={progress}", flush=True)
        if status in ("COMPLETED", "FAILED", "TERMINATED"):
            print("Already finished. Run `./demo.sh reset` to start a fresh search.", flush=True)
        else:
            print(">>> RESUMING from last checkpoint (completed steps will NOT re-run) <<<", flush=True)

    state = client.wait_for_workflow_completion(WORKFLOW_ID, timeout_in_seconds=3600)
    print(f"\n=== workflow {state.runtime_status.name} ===", flush=True)
    if state.serialized_output:
        print("Shortlist:")
        for i, c in enumerate(json.loads(state.serialized_output), start=1):
            tag = f"{c.get('verdict', '?').upper()}/{c.get('profile', '?')}"
            print(f"  {i}. {c['name']:<22} {tag:<8} {c['score']:>3}  {c.get('headline', '')}")
            if c.get("reason"):
                print(f"       why: {c['reason']}")
    print("Graph:", graph.summary(), flush=True)
    (DATA / "DONE").write_text(state.runtime_status.name)
    graph.close()
    wfr.shutdown()


if __name__ == "__main__":
    main()
