from pathlib import Path

from donor_compass import store
from donor_compass.ingest import Outcome, ingest_inbox
from tests.sample_exports import ALL, GIFTS, loaded_workspace, workspace, write


def gift_count(root: Path) -> int:
    connection = store.connect(root / ".data" / "donors.duckdb", read_only=True)
    try:
        rows = store.fetch(connection, "SELECT count(*) AS n FROM gifts")
    finally:
        connection.close()
    return int(str(rows[0]["n"]))


def test_empty_inbox_creates_the_database_once(tmp_path: Path) -> None:
    current = workspace(tmp_path)
    assert ingest_inbox(current) == ()
    assert current.database.exists()
    assert ingest_inbox(current) == ()


def test_loads_every_export_and_files_them_away(tmp_path: Path) -> None:
    current = loaded_workspace(tmp_path)
    results = ingest_inbox(current)
    assert {result.kind for result in results} == {
        "appeals",
        "constituents",
        "contacts",
        "gifts",
        "zip_context",
    }
    assert all(result.outcome is Outcome.LOADED for result in results)
    assert sorted(path.name for path in current.loaded.iterdir()) == sorted(ALL)
    assert list(current.inbox.iterdir()) == []
    assert gift_count(tmp_path) == 5


def test_same_file_twice_is_skipped(tmp_path: Path) -> None:
    current = workspace(tmp_path)
    write(current.inbox, {"gifts.csv": GIFTS})
    ingest_inbox(current)
    write(current.inbox, {"gifts again.csv": GIFTS})
    (result,) = ingest_inbox(current)
    assert result.outcome is Outcome.ALREADY_LOADED
    assert gift_count(tmp_path) == 5


def test_bad_files_go_to_couldnt_load_with_a_reason(tmp_path: Path) -> None:
    current = workspace(tmp_path)
    header = GIFTS.splitlines()[0]
    write(
        current.inbox,
        {
            "notes.xlsx": "binary",
            "mystery.csv": "a,b\n1,2\n",
            "broken gifts.csv": f"{header}\nG9,C1,not a date,5,,,,,yes,\n",
            ".DS_Store": "",
        },
    )
    results = ingest_inbox(current)
    assert [result.outcome for result in results] == [Outcome.FAILED] * 3
    why = (current.failed / "broken gifts.csv - why.txt").read_text()
    assert why == "row 2: gift_date is not a valid value\n"
    assert (current.failed / "notes.xlsx").exists()
    assert (current.inbox / ".DS_Store").exists()
    assert gift_count(tmp_path) == 0
