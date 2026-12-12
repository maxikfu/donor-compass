import hashlib
import shutil
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

import duckdb

from donor_compass import store
from donor_compass.exports import ParsedExport, UnknownExportError, read_export
from donor_compass.workspace import Workspace


class Outcome(StrEnum):
    LOADED = "loaded"
    ALREADY_LOADED = "already loaded"
    FAILED = "couldn't load"


@dataclass(frozen=True)
class FileResult:
    file_name: str
    kind: str
    rows: int
    outcome: Outcome
    problems: tuple[str, ...]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def already_loaded(connection: duckdb.DuckDBPyConnection, sha: str) -> bool:
    return bool(
        store.fetch(connection, "SELECT 1 FROM ingest_log WHERE sha256 = ?", [sha])
    )


def write_rows(
    connection: duckdb.DuckDBPyConnection, parsed: ParsedExport, path: Path, sha: str
) -> None:
    connection.executemany(parsed.spec.insert, [list(row) for row in parsed.rows])
    connection.execute(
        "INSERT INTO ingest_log (sha256, file_name, kind, rows) VALUES (?, ?, ?, ?)",
        [sha, path.name, parsed.spec.kind.value, len(parsed.rows)],
    )


def ingest_file(connection: duckdb.DuckDBPyConnection, path: Path) -> FileResult:
    if path.suffix.lower() != ".csv":
        problem = (
            "Only .csv files can be loaded. Save the export as CSV and drop it again."
        )
        return FileResult(path.name, "unknown", 0, Outcome.FAILED, (problem,))
    sha = digest(path)
    if already_loaded(connection, sha):
        return FileResult(path.name, "duplicate", 0, Outcome.ALREADY_LOADED, ())
    try:
        parsed = read_export(path)
    except UnknownExportError as error:
        return FileResult(path.name, "unknown", 0, Outcome.FAILED, (str(error),))
    kind = parsed.spec.kind.value
    if parsed.problems:
        return FileResult(path.name, kind, 0, Outcome.FAILED, parsed.problems)
    write_rows(connection, parsed, path, sha)
    return FileResult(path.name, kind, len(parsed.rows), Outcome.LOADED, ())


def pending(workspace: Workspace) -> list[Path]:
    return sorted(
        path
        for path in workspace.inbox.iterdir()
        if path.is_file() and not path.name.startswith(".")
    )


def file_away(workspace: Workspace, path: Path, result: FileResult) -> None:
    if result.outcome is Outcome.FAILED:
        target = workspace.failed / path.name
        reasons = "\n".join(result.problems)
        target.with_name(f"{path.name} - why.txt").write_text(f"{reasons}\n")
    else:
        target = workspace.loaded / path.name
    shutil.move(path, target)


def open_snapshot(workspace: Workspace) -> tuple[duckdb.DuckDBPyConnection, Path]:
    workspace.prepare()
    draft = workspace.database.with_suffix(".next")
    draft.unlink(missing_ok=True)
    if workspace.database.exists():
        shutil.copy2(workspace.database, draft)
    connection = store.connect(draft)
    store.initialize(connection)
    return connection, draft


def ensure_database(workspace: Workspace) -> None:
    if not workspace.database.exists():
        connection, draft = open_snapshot(workspace)
        connection.close()
        draft.replace(workspace.database)


def ingest_inbox(workspace: Workspace) -> tuple[FileResult, ...]:
    workspace.prepare()
    files = pending(workspace)
    if not files:
        ensure_database(workspace)
        return ()
    connection, draft = open_snapshot(workspace)
    results = tuple(ingest_file(connection, path) for path in files)
    connection.close()
    draft.replace(workspace.database)
    for path, result in zip(files, results, strict=True):
        file_away(workspace, path, result)
    return results
