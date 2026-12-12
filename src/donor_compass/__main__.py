import os
import sys
from collections.abc import Sequence
from pathlib import Path

from donor_compass import server, service, store, workspace
from donor_compass.ingest import ingest_inbox

USAGE = """usage: python -m donor_compass COMMAND

  load [FOLDER]   copy recognized exports from FOLDER, then load the drop folder
  rank            load new exports, rank donors, write the call list to Reports
  columns         list the columns ranking rules can use
  serve           run the MCP server for Claude Desktop (stdio)
  serve-http      run the MCP server over HTTP at /mcp, for Claude connectors
"""


def load(current: workspace.Workspace, source: str | None) -> int:
    if source is not None:
        names = service.stage(current, Path(source))
        sys.stdout.write(f"copied {len(names)} recognized exports\n")
    for result in ingest_inbox(current):
        sys.stdout.write(
            f"{result.outcome.value}: {result.file_name} ({result.rows} rows)\n"
        )
        for problem in result.problems:
            sys.stdout.write(f"    {problem}\n")
    return 0


def rank(current: workspace.Workspace) -> int:
    ingest_inbox(current)
    payload = service.ranked_payload(current)
    sys.stdout.write(service.to_json(payload) + "\n")
    return 1 if "error" in payload else 0


def columns(current: workspace.Workspace) -> int:
    ingest_inbox(current)
    connection = store.connect(current.database, read_only=True)
    try:
        for name, kind in service.columns(connection).items():
            sys.stdout.write(f"{name:<28}{kind}\n")
    finally:
        connection.close()
    return 0


def serve(current: workspace.Workspace, *, http: bool) -> int:
    built = server.build(current)
    if http:
        server.serve_http(built, server.http_settings(dict(os.environ)))
    else:
        built.run()
    return 0


def main(argv: Sequence[str], current: workspace.Workspace) -> int:
    match list(argv):
        case ["load"]:
            return load(current, None)
        case ["load", source]:
            return load(current, source)
        case ["rank"]:
            return rank(current)
        case ["columns"]:
            return columns(current)
        case ["serve" | "serve-http" as mode]:
            return serve(current, http=mode == "serve-http")
        case _:
            sys.stderr.write(USAGE)
            return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], workspace.current()))
