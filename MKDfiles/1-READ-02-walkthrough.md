# Workflow walkthrough: where each sponsor is used

**One-liner:** a cofounder scout for MiniMe that you can `kill -9` at any step; it auto-restarts and resumes from the exact step, with nothing lost and nothing repeated.

| # | Step | What happens | Sponsors |
|---|---|---|---|
| 1 | Start or resume | `main.py` checks Dapr for the fixed workflow id `minime-cofounder-search`; schedules it if new, otherwise resumes from the last checkpoint. | Diagrid/Dapr |
| 2 | `setup_graph` | MERGE the MiniMe startup node and the skills it needs (`data/minime.json`). | Diagrid/Dapr, Relate, Nasiko |
| 3 | `find_candidates` | Pull the candidate pool (12 mock profiles today). | Diagrid/Dapr, Nasiko |
| 4 | `enrich_profile` | Load one candidate's full profile. (Repeats per candidate.) | Diagrid/Dapr, Nasiko |
| 5 | `score_fit` | CrewAI "Cofounder Scout" (Claude Haiku) scores fit 0-100 with a reason; tokens go on the span. | Diagrid/Dapr, CrewAI, Nasiko |
| 6 | `save_to_graph` | MERGE candidate, skills and source into the graph; progress saved as workflow custom status. | Diagrid/Dapr, Relate, Nasiko |
| 7 | `build_shortlist` | Rank the top 5, write `SHORTLISTED {rank}` edges. | Diagrid/Dapr, Relate, Nasiko |
| 8 | Report | `report.py` groups the step log by process id: proves 0 repeated steps after the crash. | Relate |

**Diagrid / Dapr Workflows** - durable execution: every step is an activity whose result is checkpointed (SQLite state store today, Diagrid Catalyst later). After a crash, the workflow replays history and continues.
**CrewAI** - the scoring agent.
**Relate by Neo4j** - embedded graph (`data/graph.rl`), all writes are MERGE so a replayed step can't duplicate data.
**Nasiko** - OpenTelemetry spans per step (step, pid, tokens) to compare before and after the crash.

## Demo script (2 minutes)
1. `./demo.sh run` - watch steps stream by (pid A).
2. In a second terminal: `./demo.sh kill` - process dies mid-run.
3. Supervisor auto-restarts: "RESUMING from last checkpoint" (pid B), continues at the next candidate.
4. `./demo.sh status` - report shows two pids, 0 repeated steps, 12 candidates, 5 shortlisted; Nasiko traces show the same.
