# Next steps (after the first video cut / after the hackathon)

Both are already in main as opt-in flags; the demo config does not use them.

1. **Big-pool mode** (`TRIAGE=1`): rate all ~4,800 LinkedIn connections in ~100 checkpointed batches of 50
   (one Claude call each), then deep-dive the best `TRIAGE_DEEP`. Makes a dramatic kill-at-batch-40 / resume-at-41 demo.
   Tested in the cloud with a 230-row sample; not yet run on the Mac at full size.
2. **Luma source** (`CANDIDATE_SOURCES=...,luma`): people from the Luma Events Tracker People tab (3,506 people,
   393 at the Durable Agents Hack Day). Export the People tab as CSV to `data/private/luma.csv`
   (columns: name, website, x, bio, topics, role, luma_id). Fetches public personal websites only;
   LinkedIn / X / Instagram links are recorded, never scraped.
3. Nasiko web UI: raise Docker Desktop memory to 12-16 GB, then `docker compose up -d` in the nasiko folder.
4. Boardy: ask for columns `name, linkedin, headline, skills, location, notes`; auto-pull from Gmail subject "MiniMe cofounder CSV".
