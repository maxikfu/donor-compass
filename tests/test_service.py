import csv
from datetime import date
from pathlib import Path

from donor_compass import service
from tests.json_view import as_dict, as_list, parse
from tests.sample_exports import ALL, ready_workspace, workspace, write


def test_stage_copies_only_recognized_exports(tmp_path: Path) -> None:
    source = tmp_path / "source"
    write(source, {**ALL, "zips.csv": "zip,town\n77301,Conroe\n", "empty.csv": ""})
    current = workspace(tmp_path / "home")
    assert service.stage(current, source) == sorted(
        ["appeals.csv", "constituents.csv", "contacts.csv", "gifts.csv", "zip.csv"]
    )


def test_ranked_payload_ranks_and_writes_the_call_list(tmp_path: Path) -> None:
    current = ready_workspace(tmp_path)
    payload = service.ranked_payload(current, 1)
    donors = payload["donors"]
    assert isinstance(donors, list)
    assert len(donors) == 1
    top = as_dict(as_list(parse(service.to_json(payload))["donors"])[0])
    assert top["constituent_id"] == "C1"
    assert str(as_list(top["reasons"])[0]).startswith("Said they'd give at year end")
    report = current.reports / str(payload["report"])
    with report.open(newline="") as handle:
        rows = list(csv.reader(handle))
    assert rows[0] == [
        "rank",
        "constituent_id",
        "action",
        "score",
        "reasons",
        "outcome",
    ]
    assert [row[1] for row in rows[1:]] == ["C1", "C2"]
    assert len(as_list(service.ranked_payload(current)["donors"])) == 2


def test_ranked_payload_reports_rule_problems(tmp_path: Path) -> None:
    rules = tmp_path / "ranking.toml"
    rules.write_text("limit = 0")
    current = ready_workspace(tmp_path / "home", rules)
    payload = service.ranked_payload(current)
    assert payload["error"] == "ranking rules have problems"
    assert "limit: must be a whole number above 0" in as_list(payload["problems"])


def test_donor_payload(tmp_path: Path) -> None:
    current = ready_workspace(tmp_path)
    payload = parse(service.to_json(service.donor_payload(current, "C1")))
    assert as_dict(payload["facts"])["zip_median_income"] == 120000
    gift = as_dict(as_list(payload["recent_gifts"])[0])
    assert gift["appeal"] == "Holiday mail appeal"
    contact = as_dict(as_list(payload["recent_contacts"])[0])
    assert contact["outcome"] == "Will give at year end"
    missing = service.donor_payload(current, "C404")
    assert missing["error"] == "no donor with ID C404"


def test_dashboard_payload_summarizes_the_list(tmp_path: Path) -> None:
    payload = service.dashboard_payload(ready_workspace(tmp_path), 5)
    assert payload["by_action"] == [{"label": "call", "count": 2}]
    reasons = as_list(payload["by_reason"])
    assert as_dict(reasons[0]) == {"label": "open_promise", "count": 1}
    status = as_dict(payload["status"])
    assert status == {"donors": 4, "data_as_of": date(2026, 12, 8)}


def test_no_data_yet(tmp_path: Path) -> None:
    current = workspace(tmp_path)
    for payload in (
        service.ranked_payload(current),
        service.dashboard_payload(current, 5),
        service.donor_payload(current, "C1"),
    ):
        assert payload == {"error": service.NO_DATA}


def test_dashboard_reports_rule_problems(tmp_path: Path) -> None:
    rules = tmp_path / "ranking.toml"
    rules.write_text("limit = 0")
    payload = service.dashboard_payload(ready_workspace(tmp_path / "home", rules), 5)
    assert payload["error"] == "ranking rules have problems"


def test_encode() -> None:
    assert service.encode(date(2026, 1, 2)) == "2026-01-02"
    assert service.encode(Path("x")) == "x"
