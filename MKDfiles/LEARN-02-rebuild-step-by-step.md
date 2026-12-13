# LEARN-02: Rebuild it from scratch, step by step

New project name: **`founder-finder`** (rename freely). Eight stages. **Don't move on until each one runs and you can
answer its checkpoint question.** Keep `cofounder_Agent` open as the answer key.

Setup once:
```bash
mkdir -p ~/devLocal/mmHackathonGit/founder-finder && cd $_ && git init
python3.12 -m venv .venv && source .venv/bin/activate
pip install "diagrid[crewai]" anthropic relate-db python-dotenv opentelemetry-sdk opentelemetry-exporter-otlp-proto-http
brew install dapr/tap/dapr-cli && dapr init --slim
echo "ANTHROPIC_API_KEY=..." > .env && echo ".env" > .gitignore
```

---

## Stage 1: A plain Python loop (no durability yet)

**Goal:** feel the problem. **Concept:** progress lives in memory.

`app.py`:
```python
import time
people = ["Ada", "Bo", "Cy", "Di", "Ed"]
for p in people:
    print("scoring", p); time.sleep(2)
print("done")
```
Run `python app.py`, press Ctrl-C at "Cy", run again.
**Expected:** it starts over at Ada.
**Checkpoint:** why did it restart from the beginning? Where would you have to store progress to avoid that?

## Stage 2: The same loop as a Dapr workflow with one activity

**Concepts:** workflow (decides what to do), activity (does the work), sidecar (`daprd`, the engine), state store (where checkpoints go).

`resources/statestore.yaml`: copy from `cofounder_Agent/resources/statestore.yaml` (SQLite, `actorStateStore: "true"`).
Also copy `dapr-config.yaml`.

`app.py`:
```python
import time, dapr.ext.workflow as wf
wfr = wf.WorkflowRuntime()

@wfr.workflow(name="find")
def find(ctx: wf.DaprWorkflowContext, people: list):
    results = []
    for p in people:
        r = yield ctx.call_activity(score, input=p)   # each yield = a checkpoint
        results.append(r)
    return results

@wfr.activity(name="score")
def score(ctx, p: str) -> str:
    print("scoring", p, flush=True); time.sleep(2)
    return f"{p}: 50"

if __name__ == "__main__":
    wfr.start(); time.sleep(1)
    c = wf.DaprWorkflowClient()
    if c.get_workflow_state("run-1") is None:
        c.schedule_new_workflow(workflow=find, input=["Ada","Bo","Cy","Di","Ed"], instance_id="run-1")
    print(c.wait_for_workflow_completion("run-1", timeout_in_seconds=120).serialized_output)
    wfr.shutdown()
```
Start placement + scheduler once per boot (copy `ensure_dapr_services` from `demo.sh`, or run `~/.dapr/bin/placement &` and
`~/.dapr/bin/scheduler --etcd-data-dir data/etcd &`), then:
```bash
mkdir -p data && dapr run --app-id ff --resources-path ./resources --config ./dapr-config.yaml -- python app.py
```
**Expected:** same output as Stage 1, but slower to start.
**Checkpoint:** which function is allowed to call the network: `find` or `score`? Why?

## Stage 3: Crash and resume

**Concepts:** fixed instance id, replay, at-least-once.

Run Stage 2 again with a new id (`run-2`), and in another tab, when it prints "Cy": `pkill -9 -f "python app.py"`.
Run the same `dapr run` command again.
**Expected:** it resumes at Cy (or Di). Ada and Bo are **not** printed again.
Now add a supervisor (`run.sh`): `while true; do dapr run ... -- python app.py && break; sleep 2; done`. Kill it again:
it restarts by itself.
**Checkpoint:** "Cy" might print twice. Why is that allowed, and what does it force you to do with writes?

## Stage 4: Store results in a graph (Relate by Neo4j)

**Concepts:** embedded graph, Cypher, `MERGE` = idempotent write.

In `score`, after scoring:
```python
import relate
db = relate.connect("data/graph.rl")          # note: open it once per thread; see agent/graph.py
db.execute("MERGE (p:Person {name:$n}) SET p.score=$s", {"n": p, "s": 50})
```
Crash in the middle a few times, then count: `MATCH (p:Person) RETURN count(p) AS c` → exactly 5.
Change `MERGE` to `CREATE`, repeat, and see duplicates. Change it back.
**Checkpoint:** explain rule 3 in one sentence.

## Stage 5: Real scoring with CrewAI + Claude

**Concepts:** Agent (role, goal, backstory), Task (description, expected output), Crew.

Copy `agent/scorer.py` as the model. Minimal:
```python
from crewai import Agent, Task, Crew
scout = Agent(role="Cofounder Scout", goal="Judge cofounder fit", backstory="Startup advisor",
              llm="anthropic/claude-haiku-5-5")
t = Task(description=f"Rubric: ...\nCandidate: {p}\nReply JSON {{verdict, score, reason}}",
         expected_output="JSON", agent=scout)
out = Crew(agents=[scout], tasks=[t]).kickoff(); print(out.raw, out.token_usage)
```
Put it inside the `score` activity (never in the workflow). Crash after 2 people.
**Expected:** after the restart, tokens are spent only for people 3-5.
**Checkpoint:** why does the LLM call have to be inside an activity?

## Stage 6: Live sources

**Concepts:** fetch is a step too; results stored in workflow history so a restart never refetches.

Add a `find_people` activity that calls one public API (start with GitHub: `https://api.github.com/search/users?q=founder+in:bio`),
returns a list of dicts, and have the workflow loop over its result. Then add an `enrich` activity per person
(`/users/<login>`). Model: `agent/sources/github.py`, `agent/sources/hn.py`.
**Checkpoint:** after a crash during person 4, how many times was the search API called in total? (Answer: once.)

## Stage 7: Traces in Nasiko (OpenTelemetry)

**Concepts:** span = one step; trace = all spans of one run; OTLP exporter.

Copy `agent/tracing.py`. Wrap each activity body in `with tracer.start_as_current_span("score", context=workflow_trace, attributes={"process.pid": os.getpid()}):`.
Run Nasiko's collector (`docker compose up -d --no-deps otel-collector tempo loki` in the nasiko repo), set
`NASIKO_OTLP_ENDPOINT=http://localhost:4318`, crash and resume, then
`curl -s localhost:3200/api/traces/<trace id>` and count spans per pid.
**Checkpoint:** why derive the trace id from the run id instead of making a new one per process?

## Stage 8: The dashboard and the demo script

**Concepts:** keep the UI read-only so it can't break the agent.

Make each activity append one JSON line to `data/run_log.jsonl` (step, key, pid, verdict). Copy `agent/ui.py` + `ui.html`
(they only read that file). Write your own `demo.sh` with `run`, `kill`, `reset`, `status`. Then rehearse your
2-minute explanation from LEARN-01 section 1.
**Checkpoint:** can you draw the architecture (supervisor → app with workflow + activities ↔ Dapr sidecar → state store;
activities → CrewAI/Claude, Relate, Nasiko) from memory?

---

**Stretch goals:** Diagrid Catalyst (swap the local sidecar for 3 env vars), a human-approval step
(`ctx.wait_for_external_event("approve")`), big-pool batching (Stage 6 with 100 batches).
