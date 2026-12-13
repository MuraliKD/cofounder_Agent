# cofounder_Agent

A lean, crash-proof agent that sources and ranks cofounder candidates for **MiniMe**.
Built for the *Durable Agents Hack Day: Agents That Won't Quit* (SF, Dec 11 2026).

Main folder (event PDF, notes, demo material) is Google Drive `01,Mm-MiniMe/mm_Events_Hackathons/2026-12-11 Durable Agents`; this repo holds code only.

**The demo:** start the agent, let it do lots of steps, `kill -9` it mid-run, watch it auto-restart
and continue from the exact step it was on: no lost progress, no duplicate data, no re-spent LLM tokens.

| Piece | Role here |
|---|---|
| **Diagrid / Dapr Workflows** (`diagrid[crewai]`) | Durable execution. Every step is a checkpointed activity; after a crash the workflow resumes from history. |
| **Live web** | `hn` source reads Hacker News "Who wants to be hired?" + "looking for a cofounder" posts; `github` source searches founders on GitHub. Every fetch is a checkpointed step, so a restart never refetches. Claude turns each raw page into a profile. `CANDIDATE_SOURCES=mock` is the offline fallback. |
| **CrewAI** | The "Cofounder Scout" agent that scores each candidate's fit (LLM). Mock scoring when no key is set. |
| **Relate by Neo4j** (`relate-db`) | Embedded graph DB (`data/graph.rl`): `Startup -NEEDS-> Skill <-HAS_SKILL- Candidate -FOUND_VIA-> Source`, plus `SHORTLISTED {rank}`. All writes are `MERGE`, so repeats are harmless. |
| **Nasiko** | Tracing. Each step emits an OpenTelemetry span (with `process.pid` and token counts) to Nasiko's collector, so you can compare before/after the crash. |

## Quick start (Mac)

```bash
# one-time
brew install dapr/tap/dapr-cli python@3.13
dapr init --slim          # no Docker needed; demo.sh starts placement + scheduler itself. (Full `dapr init` needs Docker.)
./demo.sh setup           # .venv + deps + .env

# the demo
./demo.sh crashtest 15    # hands-free: runs, gets kill -9'd at 15s, auto-restarts, resumes, prints proof
```

Or drive it by hand (better on stage):

```bash
./demo.sh run             # terminal 1: agent under a supervisor that auto-restarts it
./demo.sh kill            # terminal 2: crash it whenever you like (kill -9 app + sidecar)
./demo.sh status          # progress, graph counts, and the "no repeated work" report
./demo.sh reset           # wipe state to run a fresh search
```

What you will see after the restart:

```
Found existing workflow 'minime-cofounder-search' status=RUNNING progress={"processed": 2, "total": 12, ...}
>>> RESUMING from last checkpoint (completed steps will NOT re-run) <<<
...
processes that did work : 2 (pids [32434, 32488])
  pid 32434:   8 steps  (setup_graph MiniMe -> save_to_graph c02)
  pid 32488:  31 steps  (enrich_profile c03 -> build_shortlist MiniMe)
repeated steps           : none
graph (Relate)           : {'candidates': 12, 'skills': 21, 'has_skill_edges': 37, 'shortlisted': 5}
```

## Big-pool mode (hundreds of durable steps)

`TRIAGE=1` rates every row of your LinkedIn export (~4,800) in batches of 50, one checkpointed step and one
Claude call per batch, then gives the best `TRIAGE_DEEP` the full enrich/score/graph treatment alongside the
other sources. Kill it at batch 40 and it resumes at batch 41. `TRIAGE_LIMIT=1000` for a shorter run.

## Run on Diagrid Catalyst (hosted Dapr)

Put the three values of your Catalyst project and App ID into `.env`:
`DAPR_HTTP_ENDPOINT`, `DAPR_GRPC_ENDPOINT`, `DAPR_API_TOKEN`. That's it: `demo.sh` sees them, runs the
app with no local sidecar, and the workflow engine + checkpoints live in Catalyst. Watch the run, including
the interrupted activity and its retry, in the Workflow viewer at https://catalyst.diagrid.io/workflows/executions.
Remove the three lines to go back to local Dapr.

## How it stays durable (the 3 rules)

1. **Fixed workflow instance id** (`minime-cofounder-search`). On start, `agent/main.py` asks Dapr whether that
   instance exists. If so it just waits: Dapr replays the history and continues at the first unfinished step.
2. **Workflow code is deterministic.** `agent/workflow.py::cofounder_search` only calls activities; all I/O
   (files, LLM, graph) happens inside activities, whose results Dapr stores in `data/dapr_state.db` (SQLite).
3. **Activities are idempotent.** Dapr guarantees at-least-once, so the step that was running at the moment of
   the kill may run again. Graph writes are `MERGE`, so that is harmless.

## Layout

```
agent/
  workflow.py   the durable workflow + 6 activities (setup_graph, find_candidates, enrich_profile, score_fit, save_to_graph, build_shortlist)
  main.py       start-or-resume entry point
  sources/      pluggable candidate sources (mock, csv; add Luma / YC / LinkedIn / Boardy adapters here)
  scorer.py     CrewAI scoring agent (mock heuristic when no OPENAI_API_KEY)
  graph.py      Relate by Neo4j helpers (all MERGE)
  tracing.py    OpenTelemetry -> Nasiko
  report.py     proof of no lost / repeated work (reads data/run_log.jsonl)
data/
  minime.json       what MiniMe needs in a cofounder (EDIT ME)
  candidates.json   mock candidate pool (swap for real sources)
resources/statestore.yaml   Dapr state store (SQLite file) for workflow checkpoints
demo.sh                     setup / run / kill / crashtest / status / reset
```

## Turning things on

Edit `.env`:

- `ANTHROPIC_API_KEY=...` or `OPENAI_API_KEY=...` switches scoring from mock to the CrewAI agent (default model `anthropic/claude-haiku-5-5` or `openai/gpt-4o-mini`; override with `CREWAI_LLM`).
  Token counts appear in the log, the spans, and the report, which shows tokens are not re-spent after a crash.
- `NASIKO_OTLP_ENDPOINT=http://localhost:4318` sends spans to Nasiko (run Nasiko with `docker compose up -d` from
  its repo). To have Nasiko also count LLM tokens, point `OPENAI_BASE_URL` at Nasiko's LLM router.
- All spans of a run, before and after the crash, share **one trace id** derived from the workflow id
  (`sha256("minime-cofounder-search")[:32]`), so Nasiko shows a single trace with two `process.pid` values.
- `STEP_DELAY=1.5` controls how slowly steps run so you have time to kill it.

## Next steps to extend

- Real sources: add an adapter in `agent/sources/` (see its `__init__.py`) and list it in `CANDIDATE_SOURCES`.
  `csv` already reads a LinkedIn connections export or a Luma guest list (`CANDIDATES_CSV=...`).
- Swap the SQLite state store for **Diagrid Catalyst** (managed Dapr) with no Python changes.
- A human-approval step: `ctx.wait_for_external_event("approve_shortlist")` before outreach.
- Use `diagrid.agent.crewai.DaprWorkflowAgentRunner` to make every CrewAI tool call its own durable activity.
