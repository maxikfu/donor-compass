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


def test_call_list_has_both_lists_and_writes_the_report(tmp_path: Path) -> None:
    current = ready_workspace(tmp_path)
    payload = parse(service.to_json(service.call_list_payload(current)))
    (ask,) = as_list(payload["ask"])
    (thank,) = as_list(payload["thank"])
    assert as_dict(ask)["constituent_id"] == "C1"
    assert as_dict(ask)["channel"] == "CALL"
    assert as_dict(ask)["calculation"] == "0.69 x $3,000 = $2,070"
    assert as_dict(as_dict(ask)["facts"])["zip_town"] == "Conroe"
    assert "local_need_line" not in as_dict(as_dict(ask)["facts"])
    assert as_dict(thank)["constituent_id"] == "C2"
    assert as_dict(thank)["channel"] == "EMAIL"
    assert as_dict(payload["summary"]) == {
        "ask": {"total": 1, "CALL": 1, "NOTE": 0, "EMAIL": 0},
        "thank": {"total": 1, "CALL": 0, "NOTE": 0, "EMAIL": 1},
    }
    report = current.reports / str(payload["report"])
    with report.open(newline="") as handle:
        rows = list(csv.reader(handle))
    assert tuple(rows[0]) == service.REPORT_COLUMNS
    assert [row[:4] for row in rows[1:]] == [
        ["ASK", "1", "C1", "CALL"],
        ["THANK", "1", "C2", "EMAIL"],
    ]
    assert rows[1][15:21] == ["yes", "yes", "no", "yes", "yes", "no"]
    assert rows[2][8] == ""


def test_call_list_limit_applies_per_list(tmp_path: Path) -> None:
    payload = service.call_list_payload(ready_workspace(tmp_path), 1)
    assert len(as_list(payload["ask"])) == 1
    assert len(as_list(payload["thank"])) == 1


def test_call_list_reports_model_problems(tmp_path: Path) -> None:
    model = tmp_path / "model_config.json"
    model.write_text("[]")
    payload = service.call_list_payload(ready_workspace(tmp_path / "home", model))
    assert payload == {
        "error": "ranking settings have problems",
        "problems": ["model_config.json must be a JSON object"],
    }


def test_call_list_reports_a_missing_model_file(tmp_path: Path) -> None:
    missing = tmp_path / "nowhere" / "model_config.json"
    payload = service.call_list_payload(ready_workspace(tmp_path / "home", missing))
    assert payload == {
        "error": "ranking settings have problems",
        "problems": [f"can't find the ranking settings file at {missing}"],
    }


def test_donor_payload(tmp_path: Path) -> None:
    current = ready_workspace(tmp_path)
    payload = parse(service.to_json(service.donor_payload(current, "C1")))
    facts = as_dict(payload["facts"])
    assert facts["zip_town"] == "Conroe"
    assert facts["zip_in_service_area"] is True
    gift = as_dict(as_list(payload["recent_gifts"])[0])
    assert gift["appeal"] == "Holiday mail appeal"
    contact = as_dict(as_list(payload["recent_contacts"])[0])
    assert contact["outcome"] == "Will give at year end"
    missing = service.donor_payload(current, "C404")
    assert missing["error"] == "no donor with ID C404"


def test_status(tmp_path: Path) -> None:
    payload = service.call_list_payload(ready_workspace(tmp_path))
    assert payload["status"] == {"donors": 4, "data_as_of": date(2026, 12, 8)}


def test_no_data_yet(tmp_path: Path) -> None:
    current = workspace(tmp_path)
    for payload in (
        service.call_list_payload(current),
        service.donor_payload(current, "C1"),
    ):
        assert payload == {"error": service.NO_DATA}


def test_report_flags_left_blank_when_unknown() -> None:
    assert [service.yes_no(v) for v in (True, False, None)] == ["yes", "no", ""]


def test_encode() -> None:
    assert service.encode(date(2026, 1, 2)) == "2026-01-02"
    assert service.encode(Path("x")) == "x"
