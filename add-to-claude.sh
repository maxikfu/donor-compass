#!/usr/bin/env bash
# Registers Donor Compass with Claude Code in one step.
#   ./add-to-claude.sh                     uses the data already loaded in var/
#   ./add-to-claude.sh /path/to/exports    loads those Raiser's Edge CSVs first
# Safe to rerun: it replaces the previous registration.
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
scope="${DONOR_COMPASS_SCOPE:-user}"

command -v uv >/dev/null || { echo "Install uv first: https://docs.astral.sh/uv/" >&2; exit 1; }
command -v claude >/dev/null || { echo "Install Claude Code first: https://claude.com/claude-code" >&2; exit 1; }

uv sync --directory "$here" --quiet

if [ "$#" -gt 0 ]; then
  uv run --directory "$here" python -m donor_compass load "$1"
elif [ ! -f "$here/var/.data/donors.duckdb" ]; then
  echo "No donor data yet. Rerun with the folder of exports: $0 /path/to/exports" >&2
  exit 1
fi

claude mcp remove --scope "$scope" donor-compass >/dev/null 2>&1 || true
claude mcp add --scope "$scope" donor-compass -- \
  uv run --directory "$here" --quiet python -m donor_compass serve

echo "Added. Start Claude Code and ask: show me the call list"
