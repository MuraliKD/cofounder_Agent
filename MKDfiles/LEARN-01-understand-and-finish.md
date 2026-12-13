# LEARN-01: Understand what was built, and finish it

Read this with the repo open next to it. Every section ends with something to *try* so you see it, not just read it.

## 1. The idea in one breath (say this to a judge)

> "It's a cofounder scout for MiniMe. It pulls real people from four sources, has Claude read each profile,
> a CrewAI agent screens them against my cofounder rubric, and everything lands in a graph. The whole search is a
> Dapr workflow, so every step is checkpointed. I can `kill -9` it anywhere; it restarts and continues from the
> exact step, without redoing work or paying for LLM calls twice. Nasiko traces prove it."

## 2. The one concept that matters: durable execution

A normal script keeps its progress in memory. Kill it, and the progress is gone.
A **durable workflow** writes down the result of every step (a *checkpoint*) in a database before moving on.
After a crash, the engine **replays** the workflow: for steps that already finished it hands back the saved result
instead of running them again, and real work restarts at the first unfinished step.

Three rules make that safe. Learn these; judges ask about them.

1. **Fixed workflow id.** We always use `minime-cofounder-search`. On start we ask "does this run exist?" If yes, we
   don't start over; we reattach. (`agent/main.py`)
2. **Deterministic workflow, side effects in activities.** The workflow function only decides *what to call next*.
   Anything that touches the world (HTTP, LLM, files, graph) lives in an **activity**. Replay re-runs the workflow
   function many times, so it must give the same decisions every time. (`agent/workflow.py`)
3. **Idempotent activities.** Dapr guarantees an activity runs *at least once*. The step that was running when you
   killed it may run again. So writes must be safe to repeat: the graph uses `MERGE` (create-if-missing), never `CREATE`.

**Try:** run `./demo.sh crashtest 30`, then `cat data/run_log.jsonl | tail`. Find the line where the `pid` changes.
That is the crash. Check that no `(step, key)` pair appears twice.

## 3. The sponsors: what each does here, and why it was chosen

| Product | Its job here | Why this and not something else |
|---|---|---|
| **Diagrid (Dapr Workflows)** | The durable engine: schedules steps, checkpoints results, replays after crashes. We use Diagrid's Python SDK (`diagrid[crewai]`), which installs `dapr-ext-workflow`. | Required by the hackathon. Alternatives: Temporal, AWS Step Functions. Dapr runs locally with one sidecar and switches to Diagrid Catalyst (hosted) with 3 env vars and no code change. |
| **CrewAI** | The "Cofounder Scout" agent in `agent/scorer.py`: given the rubric and a candidate, returns PASS/NO, profile A/B, score, reason. | Required. A role/goal/backstory agent is easy to read and extend (add tools, more agents). Alternative: call Claude directly (we do that for profile extraction in `agent/profile.py`). |
| **Relate by Neo4j** | Embedded graph DB in one file (`data/graph.rl`). Stores Startup, Skill, Candidate, Source and the edges between them. | Required. Embedded = no server to run. Graph = you can ask "who covers the skills MiniMe needs that nobody else covers?" in one Cypher query. Alternative: SQLite tables, Neo4j server. |
| **Nasiko** | Receives an OpenTelemetry span per step (step name, process id, tokens). All spans of a run share one trace id, so you see work before and after the crash in one trace. | Required for tracing. Standard OTel means it would also work with Jaeger, Grafana Tempo, etc. |
| **Claude (Anthropic)** | The LLM behind CrewAI and the profile extraction. Model: `claude-haiku-5-5` (fast, cheap). | Your key was available; Haiku is cheap enough to call 50+ times per run. |

## 4. Tour of the repo (open each file as you read)

| File | What it does | Read for |
|---|---|---|
| `demo.sh` | The launcher. `run` = supervisor loop that relaunches the agent when it dies. `kill` = `kill -9` the agent and sidecar. `crashtest` = run + automatic kill. `reset`, `status`, `preflight`, `ui`. | The `supervise()` loop: that is "auto-restart". |
| `resources/statestore.yaml` | Tells Dapr to keep checkpoints in `data/dapr_state.db` (SQLite). | This is *where* durability lives. |
| `agent/main.py` | Starts the workflow runtime, then either schedules the workflow (new) or reattaches (resume), waits, prints the shortlist. | Rule 1. |
| `agent/workflow.py` | **The heart.** `cofounder_search` is the workflow (only `yield ctx.call_activity(...)`). Below it, the activities: `setup_graph`, `find_candidates`, `enrich_profile`, `score_fit`, `save_to_graph`, `build_shortlist`. | Rule 2. Notice `yield`: each yield is a checkpoint. |
| `agent/sources/` | Plug-in candidate sources: `boardy`, `csv` (LinkedIn), `hn`, `github` (plus `mock`, `luma`). Each has `fetch()` and `enrich()`. | How to add a source without touching the workflow. |
| `agent/profile.py` | Claude turns a raw page into `{headline, skills, location}`. | A direct Claude API call. |
| `agent/scorer.py` | The CrewAI agent and its prompt with the rubric from `data/minime.json`. | CrewAI basics: Agent, Task, Crew. |
| `agent/graph.py` | All Relate/Cypher code. Every write is `MERGE`. Runs on one dedicated thread (Relate connections are single-thread). | Rule 3. |
| `agent/tracing.py` | OpenTelemetry setup, exports to Nasiko at `localhost:4318`, one trace id per run. | How tracing is wired. |
| `agent/report.py` | Reads `data/run_log.jsonl` and proves "0 repeated steps". | The proof judges want. |
| `agent/ui.py`, `ui.html` | Read-only live dashboard at `localhost:8765`, reads only the step log. | The visual. |
| `data/minime.json` | MiniMe's pitch and Boardy's two cofounder profiles (the rubric). | Edit this to change what "fit" means. |

## 5. Try-this exercises (15 minutes total)

1. **See a checkpoint.** `./demo.sh reset && STEP_DELAY=3 ./demo.sh run`. In another tab, after 2 candidates, `./demo.sh kill`.
   Watch the log say `RESUMING` and start at candidate 3.
2. **Break rule 3 on purpose (then undo).** In `agent/graph.py` change one `MERGE (p:Candidate` to `CREATE (p:Candidate`,
   crash during `save_to_graph` a few times, and run `./demo.sh status`: candidate count goes above the real number.
   That's why we MERGE. Revert with `git checkout agent/graph.py`.
3. **Change the rubric.** Edit `data/minime.json` (e.g. relax Profile A to 10 years), `./demo.sh reset && ./demo.sh run`, compare verdicts.
4. **Mock vs real.** `MOCK_LLM=1 CANDIDATE_SOURCES=mock ./demo.sh run`: fully offline, no tokens. Same durability.
5. **Read the graph.** After a run (agent stopped):
   `.venv/bin/python -c "from agent import graph; print(graph.run('MATCH (p:Candidate) WHERE p.verdict=\"pass\" RETURN p.name, p.profile, p.score'))"`

## 6. What's left to finish (in order)

1. **Diagrid Catalyst** (hosted Dapr + its workflow viewer, the best visual). Create an App ID in your Diagrid project,
   put `DAPR_HTTP_ENDPOINT`, `DAPR_GRPC_ENDPOINT`, `DAPR_API_TOKEN` in `.env`. `demo.sh` switches automatically.
2. **Nasiko UI.** Docker Desktop > Settings > Resources > Memory 12-16 GB, then `docker compose up -d` in `mmHackathonGit/nasiko`.
3. **Big-pool mode** (`TRIAGE=1`): all 4,800 LinkedIn connections in ~100 checkpointed batches. Known bug first:
   in `agent/triage.py` raise `max_tokens` to 4096 (Claude's thinking used up the 1024 budget, so no scores came back).
4. **Luma source:** export the Luma tracker People tab to `data/private/luma.csv`, add `luma` to `CANDIDATE_SOURCES`.
5. Boardy auto-pull from Gmail; human approval step before outreach (`ctx.wait_for_external_event`).

## 7. Questions a judge may ask, with short answers

- *What happens to the step that was running when you killed it?* It runs again (at-least-once). Our writes are MERGE, so it's harmless.
- *Where is the state?* Dapr's state store: SQLite file locally, or Diagrid Catalyst's managed store.
- *Why not just save progress to a file yourself?* You'd re-implement retries, replay, timers, waiting for humans, and exactly-once bookkeeping. The workflow engine gives you that.
- *How do you know nothing repeated?* The step log grouped by process id, and the single Nasiko trace across both processes.
- *Why a graph?* Cofounder fit is about relationships: skills needed vs covered, sources, overlaps. Cypher queries that directly.
