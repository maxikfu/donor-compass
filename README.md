# Donor Compass

A weekly "who to contact and why" list for the Montgomery County Food Bank's development team, inside Claude Desktop.

It reads the Raiser's Edge exports staff already run (donors, gifts, contact log, appeals) and builds two lists of major donors: an **ask list** (no gift yet this fiscal year) and a **thank-you list** (already gave). Each donor gets one channel (CALL, NOTE or EMAIL), its owner from Raiser's Edge, and a reason, such as *"Loyal, missing this year; $27,610 since 2024; largest gift $16,770"*. It is read-only: nothing is written back to Raiser's Edge, and a person decides every contact.

**Owner at the food bank:** Director of Development (proposed).

## Add it to Claude Desktop as a custom connector

Claude calls connectors from Anthropic's servers, so the MCP server needs a public HTTPS address on port 443. Docker serves it on `localhost:8766`, and Tailscale Funnel publishes that port.

```bash
echo "DONOR_COMPASS_PUBLIC_HOST=<mac>.<tailnet>.ts.net" > .env   # your Tailscale name
docker compose up -d --build                                   # http://localhost:8766/mcp
sudo tailscale funnel --bg 8766                                # open to the internet
```

In Claude Desktop, open **Settings → Connectors → Add custom connector** and enter `https://<mac>.<tailnet>.ts.net/mcp`. Leave sign-in empty.

There is no sign-in, so anyone with the URL can read the call list. Use it with sample data only, and close the Funnel when you finish: `sudo tailscale funnel --https=443 off`.

The server accepts requests only for `localhost:8766` and `DONOR_COMPASS_PUBLIC_HOST`. It refuses any other host name with status 421.

## Add it to Claude in one step

Needs [uv](https://docs.astral.sh/uv/) and Claude Code. From this folder:

```bash
./add-to-claude.sh ../impact-labs-december-2026/data
```

This loads the exports in that folder, then runs `claude mcp add` for every project on this machine. Once data is loaded, run `./add-to-claude.sh` with no folder to re-register. Rerunning is safe. To remove it, run `claude mcp remove donor-compass -s user`.

## What Claude Desktop gets

Three read-only tools. The MCP server runs **locally** on the staff laptop over stdio: Claude Desktop starts it, and nothing is hosted.

| Tool | What it shows |
|---|---|
| `show_call_list` | **Interactive dashboard**: suggested actions, why donors are on the list (click to filter), the ranked list, and each donor's gifts and contacts on click |
| `list_donors_to_contact` | The same two lists as JSON, for Claude to reason over |
| `get_donor` | One donor's giving summary, recent gifts and contacts |

There is **no tool for loading data**. Claude can't add, read or upload files.

## Refreshing the data (done by a person, outside the chat)

1. Export the four standard queries from Raiser's Edge as CSV (same columns as the sample files).
2. Put them in `Donor Compass/Drop exports here` and run `load` (see below). File names don't matter.
3. Files move to `Loaded/`, or to `Couldn't load/` with a `- why.txt` note explaining the problem.

## What Claude sees

- Donor IDs, giving patterns and staff-contact categories only.
- **Donor names are never stored or sent.** The ingest step drops `display_name`, and staff look names up in Raiser's Edge.
- Tool outputs are built from a fixed allow-list of fields (`LIST_FIELDS` and `DETAIL_FIELDS` in `src/donor_compass/service.py`). `tests/test_privacy.py` fails the build if a planted donor name ever shows up in any tool output.

## Run it

Requires [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run python -m donor_compass load ../impact-labs-december-2026/data
uv run python -m donor_compass rank
```

| Command | What it does |
|---|---|
| `load [FOLDER]` | Copies recognized exports from FOLDER (optional) into the drop folder, then loads them |
| `rank` | Loads new exports, ranks donors, prints JSON, writes `Reports/call-list-<date>.csv` |
| `serve` | Runs the MCP server for Claude Desktop (local stdio) |
| `serve-http` | Runs the MCP server over HTTP at `/mcp`, for connectors (the Docker default) |

Settings come from environment variables: `DONOR_COMPASS_HOME` sets the working folder (default `./var`) and `DONOR_COMPASS_MODEL` sets the ranking settings (default `config/model_config.json`).

### Connect Claude Desktop

Add this to `claude_desktop_config.json`, then restart Claude Desktop:

```json
{
  "mcpServers": {
    "donor-compass": {
      "command": "/Users/YOU/.local/bin/uv",
      "args": ["--directory", "/path/to/donor-compass", "run", "python", "-m", "donor_compass", "serve"],
      "env": { "DONOR_COMPASS_HOME": "/Users/YOU/Donor Compass" }
    }
  }
}
```

### With Docker

```bash
docker build -t donor-compass .
```

```json
{
  "mcpServers": {
    "donor-compass": {
      "command": "docker",
      "args": ["run", "-i", "--rm",
               "-v", "/Users/YOU/Donor Compass:/data",
               "donor-compass", "serve"]
    }
  }
}
```

Load data with the same image (a person runs this, not Claude):

```bash
docker run --rm -v "/Users/YOU/Donor Compass:/data" -v "/path/to/exports:/seed:ro" donor-compass load /seed
```

## For the team: changing things safely

**Ranking (Sarai): edit `config/model_config.json` only.** It holds every number in the 4 steps:

1. **Pool:** lifetime giving since 2024 of at least `pool.min_lifetime_giving`, or one gift of at least `pool.min_largest_gift`.
2. **Lists:** gave this fiscal year → thank-you list. Do-not-solicit donors are never asked. Everyone else is matched to a giving pattern (`patterns`, keyed by gave FY25 and FY26).
3. **Priority** = the pattern's `chance` × lifetime giving since 2024, highest first.
4. **Channel:** by rank on the ask list (`ask_channel_by_rank`), by gift size on the thank-you list (`thank_channel_by_gift`). No phone or no email on file means a note instead.

Run `uv run python -m donor_compass rank` to see the result. The Docker image carries its own copy of the file, so run `docker compose up -d --build` after an edit. A mistake in the file is reported by name (*"patterns.yes,yes.chance: must be between 0 and 1"*). The tests read the shipped file, so a broken one can't be merged. On a real export, recompute the chances with Sarai's backtest and update `patterns`.

**ZIP context (Jorge): drop `zip_context.csv` in the folder like any export.** It holds public, area-level data per ZIP code (CDC PLACES, IRS SOI), never anything about a person. Its `local_need_line` shows in each donor's detail as a talking point, for example *"About 29% of adults in Conroe (77301) report food insecurity."* ZIP data is not used in the ranking.

## How it fits together

```
Drop exports here/ ──▶ ingest (detect by header, validate, merge) ──▶ DuckDB snapshot
                                                                         │
              config/model_config.json ──▶ ranking ◀── constituents + donor_features
                                                   │
                         MCP tools (IDs only) ◀────┴────▶ Reports/call-list-<date>.csv
```

- `exports.py`: the known export formats, recognized by their header row.
- `ingest.py`: loads the drop folder into a copy of the database, then swaps it in, so a bad file never breaks the live data.
- `features.py`: one row of signals per donor (lapsed, open promise, failed card, tour asked for and not given, and more).
- `model.py`: reads and checks `model_config.json`.
- `ranking.py`: Sarai's 4 steps. On the sample data its output matches her `donor_actions.csv` cell for cell.
- `service.py` and `server.py`: allow-listed payloads and the MCP tools.
- `ui/call_list.html` and `widget.py`: the dashboard. `ui/ext-apps.js` is the official MCP Apps runtime (`@modelcontextprotocol/ext-apps` 2.0.4, MIT), inlined because the widget sandbox blocks CDN scripts.

## Real vs. sample

All data is the invented sample data from the Impact Lab. "As of" is the newest gift date in the data (Dec 8, 2026). The chances 0.69 / 0.35 / 0.15 come from the invented gift history, so they are not the food bank's real numbers. The ZIP figures are real public data.

## Development

`uv run python check.py` must exit 0: ruff, strict mypy (no `Any`), no comments, and 100% branch coverage. See `GUARDRAILS.md` and `CLAUDE.md`.
