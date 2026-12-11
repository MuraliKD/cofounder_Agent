# Making the cofounder agent live: candidate sources

Branch: `live-sources` (main and the hackathon demo are untouched; the demo still runs `CANDIDATE_SOURCES=mock`).

## How it plugs in
Each source is a module in `agent/sources/` that returns people as `{id, name, headline, skills, location, source, url}`.
Turn sources on in `.env`: `CANDIDATE_SOURCES=linkedin,luma,yc_cfm,boardy`. The durable workflow does not change.
Anyone with a LinkedIn URL gets the id `li:<profile-slug>` in every source, so a person found on Luma *and* in your
connections is one node in the graph. All real people data goes in `data/private/`, which git ignores.

| Source | How data gets in | Within the site's terms? |
|---|---|---|
| **LinkedIn** (`linkedin`) | Your own export: LinkedIn > Settings > Data privacy > Get a copy of your data > Connections. Drop `Connections.csv` in `data/private/`. Titles are matched to MiniMe's needed skills; non-matches are skipped and the list is capped at 150 (`LINKEDIN_MAX`) to bound LLM cost. | Yes: LinkedIn's own export of your own data. No scraping, no LinkedIn API. |
| **Luma** (`luma`) | (a) One CSV per event in `data/private/luma/` (name it after the event, e.g. `sf-2pgv.csv`): a host's guest-CSV export shared with you, or a sheet you fill in from people you met (template `data/templates/luma_guests.csv`). (b) Luma API (`LUMA_API_KEY`, `LUMA_EVENT_IDS`) only for events on a calendar you manage. | Yes. Luma's terms allow access only through its supported interfaces, and the API needs Luma Plus and only covers your own calendar. Scraping other hosts' guest pages is out. |
| **YC Co-Founder Matching** (`yc_cfm`) | No API or export exists, and YC's terms forbid scraping and harvesting users' contact info. You add profiles you viewed or matched with to `data/private/yc_cfm.csv` (template `data/templates/manual_people.csv`). | Yes, manual only. |
| **Boardy** (`boardy`) | One row per intro, copied from Boardy's intro emails into `data/private/boardy.csv` (same template). Later: read intro emails via the Gmail connector and fill the sheet automatically. | Yes, it's your own email. |

## Next steps after the hackathon
1. Run with your real `Connections.csv` and tune the skill hints (`agent/sources/_people.py`).
2. Optional `enrich()` step: Claude reads each shortlisted person's headline/notes for a better skills guess.
3. Boardy via Gmail: Boardy now emails CSVs with the subject "MiniMe cofounder CSV". Plan: search Gmail for that subject (read-only),
   save each attachment to `data/private/boardy/<message-id>.csv`, and have the `boardy` source read every file there.
   Map Boardy's column names in the adapter, so Boardy doesn't need to change its format.
4. Outreach stays human: the agent shortlists, you send messages.
