import json
from pathlib import Path

from donor_compass import service, store
from tests.json_view import as_dict, as_list, parse
from tests.sample_exports import PLANTED_NAME, ready_workspace


def test_names_never_reach_any_tool_output(tmp_path: Path) -> None:
    current = ready_workspace(tmp_path)
    outputs = [
        service.to_json(service.call_list_payload(current)),
        service.to_json(service.donor_payload(current, "C1")),
    ]
    for output in outputs:
        assert PLANTED_NAME not in output
        assert "display_name" not in output


def test_names_are_never_stored(tmp_path: Path) -> None:
    current = ready_workspace(tmp_path)
    connection = store.connect(current.database, read_only=True)
    try:
        rows = store.fetch(connection, "SELECT * FROM constituents")
    finally:
        connection.close()
    assert PLANTED_NAME not in json.dumps(rows, default=str)


def test_model_sees_only_allow_listed_facts(tmp_path: Path) -> None:
    current = ready_workspace(tmp_path)
    ranked = parse(service.to_json(service.call_list_payload(current)))
    entries = [*as_list(ranked["ask"]), *as_list(ranked["thank"])]
    assert entries
    for donor in entries:
        assert set(as_dict(as_dict(donor)["facts"])) == set(service.ACTION_FIELDS)
    detail = parse(service.to_json(service.donor_payload(current, "C1")))
    assert set(as_dict(detail["facts"])) == set(service.DETAIL_FIELDS)
