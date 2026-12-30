# How to demo (one page)

**Setup, once:** `cd ~/devLocal/mmHackathonGit/"Diagrid-Neo4J-Durable-Agents cofounder" && git pull`

**Right before:**
1. `./demo.sh preflight`: everything should say yes / reachable / free.
2. `./demo.sh reset`: fresh search, fresh trace.
3. Do Not Disturb on. `caffeinate -dims` in a spare tab.

**Live dashboard (the visual):** in a separate tab run `./demo.sh ui`; it opens http://localhost:8765.
It only reads the step log, so it can't disturb the agent. Put it beside the terminal.

**The demo:**
1. Terminal 1: `./demo.sh run` and let 3-4 candidates finish (about 40 s).
2. Terminal 2: `./demo.sh kill`.
3. Terminal 1 restarts by itself: point at `RESUMING` and the new pid.
4. When it finishes: shortlist with "why:" lines, then the run report (`repeated steps: none`).
5. Anytime: `./demo.sh status` shows progress + report.

**Hands-free version:** `./demo.sh crashtest 40` (kills itself at 40 s).

**If something goes wrong:**
| Problem | Fix |
|---|---|
| Port busy / old run | `./demo.sh reset` |
| A live source is slow or down | in `.env`: `CANDIDATE_SOURCES=csv` (LinkedIn only) or `mock` (offline) |
| No LLM / rate limit | `MOCK_LLM=1 ./demo.sh run` (heuristic scores) |
| Says "Already finished" | `./demo.sh reset` |

**Where things are:** graph `data/graph.rl` · checkpoints `data/dapr_state.db` (or Diagrid Catalyst) · step log `data/run_log.jsonl` · traces in Nasiko (trace id printed at start).
