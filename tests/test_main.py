import runpy
import sys
from pathlib import Path

import pytest

from donor_compass import __main__ as cli
from donor_compass import server
from donor_compass.workspace import Workspace, current, from_environment
from tests.sample_exports import ALL, loaded_workspace, workspace, write

ENTRY = Path(__file__).parents[1] / "src" / "donor_compass" / "__main__.py"


def test_load_from_a_folder(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source = tmp_path / "source"
    write(source, ALL)
    write(source, {"broken.csv": ALL["gifts.csv"] + "G9,C1,bad,1,,,,,yes,\n"})
    assert cli.main(["load", str(source)], workspace(tmp_path / "home")) == 0
    out = capsys.readouterr().out
    assert "copied 6 recognized exports" in out
    assert "loaded: gifts.csv (5 rows)" in out
    assert "    row 7: gift_date is not a valid value" in out


def test_load_the_drop_folder(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["load"], loaded_workspace(tmp_path)) == 0
    assert "loaded: constituents.csv (4 rows)" in capsys.readouterr().out


def test_rank(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["rank"], loaded_workspace(tmp_path)) == 0
    assert '"constituent_id": "C1"' in capsys.readouterr().out


def test_rank_with_broken_rules(tmp_path: Path) -> None:
    rules = tmp_path / "ranking.toml"
    rules.write_text("limit = 0")
    assert cli.main(["rank"], loaded_workspace(tmp_path / "home", rules)) == 1


def test_columns(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["columns"], loaded_workspace(tmp_path)) == 0
    assert "promise_open" in capsys.readouterr().out


class FakeServer:
    ran = False
    http_port = 0

    def run(self) -> None:
        FakeServer.ran = True


def fake_build(_workspace: Workspace) -> FakeServer:
    return FakeServer()


def test_serve(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(server, "build", fake_build)
    assert cli.main(["serve"], workspace(tmp_path)) == 0
    assert FakeServer.ran


def fake_serve_http(_built: object, settings: server.HttpSettings) -> None:
    FakeServer.http_port = settings.port


def test_serve_http(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(server, "build", fake_build)
    monkeypatch.setattr(server, "serve_http", fake_serve_http)
    monkeypatch.setenv("DONOR_COMPASS_PORT", "9001")
    assert cli.main(["serve-http"], workspace(tmp_path)) == 0
    assert FakeServer.http_port == 9001


def test_usage(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["dance"], workspace(tmp_path)) == 2
    assert "usage:" in capsys.readouterr().err


def test_environment() -> None:
    assert from_environment({}) == Workspace(Path("var"), Path("config/ranking.toml"))
    assert from_environment(
        {"DONOR_COMPASS_HOME": "/h", "DONOR_COMPASS_RULES": "/r.toml"}
    ) == Workspace(Path("/h"), Path("/r.toml"))
    assert isinstance(current(), Workspace)


def test_module_entry_point(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DONOR_COMPASS_HOME", str(tmp_path))
    monkeypatch.setattr(sys, "argv", ["donor_compass"])
    with pytest.raises(SystemExit) as exited:
        runpy.run_path(str(ENTRY), run_name="__main__")
    assert exited.value.code == 2
