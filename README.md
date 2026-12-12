# Donor Compass

A weekly "who to contact and why" list for the Montgomery County Food Bank's development team, inside Claude Desktop.

It reads the Raiser's Edge exports staff already run (donors, gifts, contact log, appeals), ranks donors with rules the team can edit, and gives each donor an action (call, card, visit) and a one-line reason, such as *"Said they'd give at year end 22 days ago; no gift since"*. It is read-only: nothing is written back to Raiser's Edge, and a person decides every contact.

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
| `list_donors_to_contact` | The same ranked list as JSON, for Claude to reason over |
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
| `columns` | Lists the columns ranking rules can use |
| `serve` | Runs the MCP server for Claude Desktop (local stdio) |
| `serve-http` | Runs the MCP server over HTTP at `/mcp`, for connectors (the Docker default) |

Settings come from environment variables: `DONOR_COMPASS_HOME` sets the working folder (default `./var`) and `DONOR_COMPASS_RULES` sets the rules file (default `config/ranking.toml`).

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
               "-v", "/path/to/donor-compass/config:/app/config:ro",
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

**Ranking rules (Sarai): edit `config/ranking.toml` only.** Every rule has `when` conditions, `points`, an `action` and a `reason` template. Run `uv run python -m donor_compass rank` to see the result. A typo in a column name is reported with a suggestion (*"unknown column 'lifetime_givin' (did you mean lifetime_giving?)"*). The test suite also checks the shipped rules file, so a broken rule can't be merged.

**Neighborhood data (Jorge): produce one CSV and drop it in the folder like any export:**

```
zip,zip_median_income,zip_pct_bachelors,zip_median_home_value
77301,58000,24.1,215000
```

Use public US Census ACS figures, **by ZIP code only. Never look up individual people.** The values show up as `zip_*` columns that rules can use.

**New signals (developers):** add a column to the `donor_features` view in `src/donor_compass/features.py`. It becomes usable in rules right away.

## How it fits together

```
Drop exports here/ ──▶ ingest (detect by header, validate, merge) ──▶ DuckDB snapshot
                                                                         │
                         config/ranking.toml ──▶ rank ◀── donor_features view
                                                   │
                         MCP tools (IDs only) ◀────┴────▶ Reports/call-list-<date>.csv
```

- `exports.py`: the known export formats, recognized by their header row.
- `ingest.py`: loads the drop folder into a copy of the database, then swaps it in, so a bad file never breaks the live data.
- `features.py`: one row of signals per donor (lapsed, open promise, failed card, tour asked for and not given, and more).
- `rules.py` and `rank.py`: the rules file and the scoring.
- `service.py` and `server.py`: allow-listed payloads and the MCP tools.
- `ui/call_list.html` and `widget.py`: the dashboard. `ui/ext-apps.js` is the official MCP Apps runtime (`@modelcontextprotocol/ext-apps` 2.0.4, MIT), inlined because the widget sandbox blocks CDN scripts.

## Real vs. sample

All data is the invented sample data from the Impact Lab. "As of" is the newest gift date in the data (Dec 8, 2026). Starter rules and weights are a first guess, to be tuned with development staff.

## Development

`uv run python check.py` must exit 0: ruff, strict mypy (no `Any`), no comments, and 100% branch coverage. See `GUARDRAILS.md` and `CLAUDE.md`.
