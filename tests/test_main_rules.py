import runpy
import sys
from pathlib import Path

import pytest

from tools.main_rules import changed, files_under, main, overlay

SCRIPT = Path(__file__).parents[1] / "tools" / "main_rules.py"


def tree(root: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return root


@pytest.fixture()
def base(tmp_path: Path) -> Path:
    return tree(
        tmp_path / "base",
        {"ruff.toml": "strict", "tools/check.py": "main", "src/app.py": "base app"},
    )


@pytest.fixture()
def head(tmp_path: Path) -> Path:
    return tree(
        tmp_path / "head",
        {"ruff.toml": "strict", "tools/check.py": "main", "src/app.py": "head app"},
    )


def test_files_under_skips_pycache_and_missing(base: Path) -> None:
    tree(base, {"tools/__pycache__/check.pyc": "bytecode"})
    assert files_under(base, "tools/") == {"tools/check.py": b"main"}
    assert files_under(base, "ruff.toml") == {"ruff.toml": b"strict"}
    assert files_under(base, "mypy.ini") == {}


def test_unchanged_guardrails_pass(base: Path, head: Path) -> None:
    assert changed(base, head) == []


def test_edited_added_and_deleted_guardrails_are_flagged(
    base: Path, head: Path
) -> None:
    tree(head, {"ruff.toml": "loose", "tools/extra.py": "new", ".coveragerc": "x"})
    assert changed(base, head) == [".coveragerc", "ruff.toml", "tools/"]


def test_overlay_restores_main_guardrails_only(base: Path, head: Path) -> None:
    tree(head, {"ruff.toml": "loose", "tools/extra.py": "new", "mypy.ini": "x"})
    tree(base, {"tools/__pycache__/check.pyc": "bytecode"})
    overlay(base, head)
    assert changed(base, head) == []
    assert not (head / "tools" / "extra.py").exists()
    assert not (head / "tools" / "__pycache__").exists()
    assert not (head / "mypy.ini").exists()
    assert (head / "src" / "app.py").read_text() == "head app"


def test_main_flags_and_overlays(
    base: Path, head: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["flag", str(base), str(head)]) == 0
    tree(head, {"ruff.toml": "loose"})
    assert main(["flag", str(base), str(head)]) == 1
    assert capsys.readouterr().out == "guardrail changed: ruff.toml\n"
    assert main(["overlay", str(base), str(head)]) == 0
    assert main(["flag", str(base), str(head)]) == 0


def test_runs_as_script(
    base: Path, head: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sys, "argv", ["main_rules", "flag", str(base), str(head)])
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_path(str(SCRIPT), run_name="__main__")
    assert exit_info.value.code == 0
