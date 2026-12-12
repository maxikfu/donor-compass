import asyncio
from http import HTTPStatus
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from donor_compass import server
from donor_compass.ingest import ingest_inbox
from donor_compass.workspace import Workspace
from tests.json_view import as_dict, as_list, parse
from tests.sample_exports import loaded_workspace


def ready(root: Path) -> Workspace:
    current = loaded_workspace(root)
    ingest_inbox(current)
    return current


def test_exposes_three_read_only_tools_and_the_widget(tmp_path: Path) -> None:
    built = server.build(ready(tmp_path))
    tools = asyncio.run(built.list_tools())
    assert sorted(tool.name for tool in tools) == [
        "get_donor",
        "list_donors_to_contact",
        "show_call_list",
    ]
    assert all(tool.annotations and tool.annotations.read_only_hint for tool in tools)
    (call_list,) = [tool for tool in tools if tool.name == "show_call_list"]
    meta = as_dict(call_list.meta)
    resources = asyncio.run(built.list_resources())
    assert [str(resource.uri) for resource in resources] == [
        as_dict(meta["ui"])["resourceUri"]
    ]


def test_tools(tmp_path: Path) -> None:
    tools = server.Tools(ready(tmp_path))
    dashboard = parse(tools.show_call_list(1))
    assert len(as_list(dashboard["donors"])) == 1
    assert len(as_list(parse(tools.list_donors_to_contact(1))["donors"])) == 1
    assert parse(tools.get_donor("C2"))["constituent_id"] == "C2"


INITIALIZE = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "test", "version": "1"},
    },
}


def post_initialize(tmp_path: Path, host: str) -> int:
    settings = server.HttpSettings("127.0.0.1", 8766, "donors.example.ts.net")
    app = server.build(ready(tmp_path)).streamable_http_app(
        stateless_http=True, transport_security=server.http_security(settings)
    )
    with TestClient(app) as client:
        response = client.post(
            "/mcp",
            json=INITIALIZE,
            headers={"host": host, "accept": "application/json, text/event-stream"},
        )
    return response.status_code


def test_http_answers_on_local_and_public_hosts(tmp_path: Path) -> None:
    assert post_initialize(tmp_path / "a", "localhost:8766") == HTTPStatus.OK
    assert post_initialize(tmp_path / "b", "donors.example.ts.net") == HTTPStatus.OK


def test_http_refuses_other_hosts(tmp_path: Path) -> None:
    status = post_initialize(tmp_path, "attacker.example")
    assert status == HTTPStatus.MISDIRECTED_REQUEST


def test_http_settings_from_environment() -> None:
    assert server.http_settings({}) == server.HttpSettings("127.0.0.1", 8766, None)
    assert server.http_settings(
        {
            "DONOR_COMPASS_HOST": "192.168.1.10",
            "DONOR_COMPASS_PORT": "9000",
            "DONOR_COMPASS_PUBLIC_HOST": "mac.tail.ts.net",
        }
    ) == server.HttpSettings("192.168.1.10", 9000, "mac.tail.ts.net")


def test_serve_http_runs_streamable_http(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[dict[str, object]] = []

    def record(**options: object) -> None:
        calls.append(options)

    built = server.build(ready(tmp_path))
    monkeypatch.setattr(built, "run", record)
    server.serve_http(built, server.HttpSettings("192.168.1.10", 9000, None))
    assert calls[0]["transport"] == "streamable-http"
    assert calls[0]["port"] == 9000
    assert calls[0]["stateless_http"] is True
