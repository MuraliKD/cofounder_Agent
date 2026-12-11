# Submission: MiniMe Cofounder Scout, an agent that won't quit

**Repo:** https://github.com/MuraliKD/cofounder_Agent
**Architecture page:** MKDfiles/architecture.html (PDF: MKDfiles/architecture.pdf)

## Problem
Finding a cofounder means hours of digging through LinkedIn, Hacker News, GitHub and event lists, then judging fit.
An agent can do it, but a long multi-step agent run that dies halfway (laptop sleeps, process crashes, API times out)
usually starts over: it re-fetches everything, re-pays for every LLM call, and can write duplicates.

## What it does
For my startup MiniMe, the agent runs a ~60-step live search:
1. **Find** candidates live from three sources: my LinkedIn connections export, Hacker News ("Who wants to be hired?"
   and "looking for a cofounder" posts) and GitHub founder search.
2. **Enrich** each person: fetch their page live, and Claude extracts role, skills and location.
3. **Screen** each person with a CrewAI "Cofounder Scout" agent (Claude Haiku) against MiniMe's two cofounder
   profiles (Systems/CTO and Agentic): PASS or NO, which profile, a score and a reason citing the rubric's hard fails
   and strong signals.
4. **Save** everyone into a graph (Startup NEEDS Skill, Candidate HAS_SKILL Skill, FOUND_VIA Source).
5. **Shortlist** the top 5 with reasons.

Kill it with `kill -9` at any point. A supervisor restarts it, and it **resumes at the exact step it was on**:
no re-fetching, no re-paid LLM calls, no duplicate graph nodes. A run report proves it (steps grouped by process id:
0 repeated), and so does a single Nasiko trace with spans from both processes.

## How each sponsor is used
- **Diagrid (Dapr Workflows, `diagrid[crewai]` SDK):** the whole search is a durable workflow; every fetch, LLM call
  and write is an activity whose result is checkpointed. On restart the workflow replays history and continues.
  Runs on local Dapr or on **Diagrid Catalyst** (hosted) by setting three env vars.
- **CrewAI:** the Cofounder Scout agent that scores each candidate's fit and explains why.
- **Relate by Neo4j:** embedded graph DB (`graph.rl`) for candidates, skills and sources. Every write is a Cypher
  MERGE, so an activity retried after a crash can't create duplicates.
- **Nasiko:** OpenTelemetry spans per step (step, process id, tokens) sent to Nasiko's collector. All spans of a run
  share one trace id, so the trace shows the work before the kill and after the restart, with no repeated step.

## Result (live run on real people)
18 live candidates from 4 sources, 57 checkpointed steps, killed after 4 candidates, resumed and finished in ~3 minutes.
**0 steps repeated, 0 tokens re-spent** (47k Claude tokens total). 5 PASS / 13 NO against MiniMe's rubric; #1 was
Boardy's systems pick (PASS, Profile A). One Nasiko trace: 25 spans from the killed process, 81 from the restarted one.

## Try it
```
./demo.sh setup && dapr init --slim
./demo.sh crashtest 30      # run, kill -9 at 30s, auto-restart, resume, report
```
