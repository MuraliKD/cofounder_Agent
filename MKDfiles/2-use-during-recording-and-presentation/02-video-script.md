# Video script (about 2.5 minutes)

Before recording: `./demo.sh preflight`, `./demo.sh reset`, Do Not Disturb on, `caffeinate -dims` in a spare tab.
Layout: terminal 1 (left, big font), terminal 2 (small, bottom right), browser with MKDfiles/2-use-during-recording-and-presentation/03-architecture.html.

| Time | Show | Say |
|---|---|---|
| 0:00-0:20 | Architecture page, top | "I'm Krishna, building MiniMe. Finding a cofounder is a long, multi-step search, and agents that do long work die halfway and start over. This one doesn't quit." |
| 0:20-0:45 | Architecture diagram | "It's a Dapr workflow on Diagrid. Each step is checkpointed. CrewAI scores people, Relate by Neo4j stores the graph, Nasiko traces every step." |
| 0:45-1:15 | Terminal 1: `./demo.sh run` | "It's pulling live candidates: my LinkedIn connections, Hacker News and GitHub. Claude reads each profile, the CrewAI scout scores fit and explains why." Point at a `->` reason line. |
| 1:15-1:30 | Terminal 2: `./demo.sh kill` | "Now I kill it. kill -9, no graceful shutdown." Point at the 💥 lines. |
| 1:30-1:50 | Terminal 1 | "The supervisor restarts it. It finds the same workflow and resumes from the checkpoint: candidate 4, not candidate 1. New process id, same run." Point at RESUMING + new pid. |
| 1:50-2:10 | End of run: shortlist + run report | "Top 5 with reasons. And the proof: two processes, every step ran exactly once, zero repeated, no tokens paid twice, no duplicate nodes in the graph." |
| 2:10-2:30 | Nasiko trace (or Diagrid workflow viewer if on Catalyst) | "Same story in the trace: one trace, spans from both processes, nothing repeated. That's a cofounder agent that won't quit." |

Backup if a live source is slow: set `CANDIDATE_SOURCES=csv` (LinkedIn only), or `mock` for fully offline.
