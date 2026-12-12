import io
import json
import runpy
import sys
from pathlib import Path

import pytest

from tools.protect import ROOT, verdict

SCRIPT = Path(__file__).parents[1] / "tools" / "protect.py"


def edit(path: str) -> dict[str, object]:
    return {"tool_name": "Edit", "tool_input": {"file_path": path}}


def bash(command: str) -> dict[str, object]:
    return {"tool_name": "Bash", "tool_input": {"command": command}}


@pytest.mark.parametrize(
    "path",
    [
        "ruff.toml",
        "tools/check.py",
        "tests/test_samples.py",
        "tests/test_no_skips.py",
        ".claude/settings.json",
        ".cursor/hooks.json",
        str(ROOT / "mypy.ini"),
        "src/../pytest.ini",
    ],
)
def test_edit_of_guardrail_is_blocked(path: str) -> None:
    assert verdict(edit(path)) is not None


@pytest.mark.parametrize(
    "path",
    [
        "src/app/example.py",
        "tests/test_example.py",
        "/elsewhere/ruff.toml",
        "README.md",
    ],
)
def test_edit_elsewhere_is_allowed(path: str) -> None:
    assert verdict(edit(path)) is None


def test_notebook_path_is_checked() -> None:
    event: dict[str, object] = {
        "tool_name": "NotebookEdit",
        "tool_input": {"notebook_path": "tools/x.ipynb"},
    }
    assert verdict(event) is not None


def test_missing_fields_are_allowed() -> None:
    assert verdict(bash("sed -i s/ALL/E/ ruff.toml")) is None
    assert verdict({"tool_name": "Edit"}) is None


def test_runs_as_hook(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["protect"])
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(edit("ruff.toml"))))
    with pytest.raises(SystemExit) as blocked:
        runpy.run_path(str(SCRIPT), run_name="__main__")
    assert blocked.value.code == 2
    assert "ruff.toml is a guardrail" in capsys.readouterr().err
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(edit("README.md"))))
    with pytest.raises(SystemExit) as allowed:
        runpy.run_path(str(SCRIPT), run_name="__main__")
    assert allowed.value.code == 0
