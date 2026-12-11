"""Wipe the workflow instance (used by `./demo.sh reset`, needed in Catalyst mode where state is remote)."""
import dapr.ext.workflow as wf

from .config import WORKFLOW_ID


def purge() -> None:
    client = wf.DaprWorkflowClient()
    state = client.get_workflow_state(WORKFLOW_ID)
    if state is None:
        print("no workflow instance to purge"); return
    if state.runtime_status.name not in ("COMPLETED", "FAILED", "TERMINATED"):
        client.terminate_workflow(WORKFLOW_ID)
        client.wait_for_workflow_completion(WORKFLOW_ID, timeout_in_seconds=30)
    client.purge_workflow(WORKFLOW_ID)
    print(f"purged workflow {WORKFLOW_ID}")


if __name__ == "__main__":
    purge()
