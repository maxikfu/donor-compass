import runpy
import sys
from pathlib import Path

import pytest

from tools.no_comments import find_violations, main

SCRIPT = Path(__file__).parents[1] / "tools" / "no_comments.py"


def codes(source: str) -> list[str]:
    return [code for _, _, code, _ in find_violations(source.encode())]


@pytest.mark.parametrize(
    "source",
    [
        "x = 1  # trailing\n",
        "# only a comment\n",
        "#!/usr/bin/env python3\nx = 1\n",
        "# -*- coding: utf-8 -*-\nx = 1\n",
        "import os  # noqa: F401\n",
        "x = 1  # type: ignore[assignment]\n",
        "if x:  # pragma: no cover\n    pass\n",
        "# fmt: off\n",
        "# mypy: ignore-errors\n",
        'x = f"{1 # inside\n}"\n',
    ],
)
def test_comment_is_rejected(source: str) -> None:
    assert codes(source) == ["NC001"]


@pytest.mark.parametrize(
    "source",
    [
        '"""Module docstring."""\n',
        'def f() -> None:\n    """Function docstring."""\n',
        'class C:\n    """Class docstring."""\n',
        'x = 1\n"explains x"\n',
    ],
)
def test_string_statement_is_rejected(source: str) -> None:
    assert codes(source) == ["NC002"]


@pytest.mark.parametrize(
    "source",
    [
        "",
        'x = "# not a comment"\n',
        'x = f"{1}#"\n',
        'x = """\n# not a comment\n"""\n',
        'x = t"#{1}"\n',
        "class P:\n    ...\n",
        'b"bytes"\n',
    ],
)
def test_clean_source_passes(source: str) -> None:
    assert codes(source) == []


def test_main_reports_and_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bad = tmp_path / "bad.py"
    bad.write_text("x = 1  # why\n")
    assert main([str(bad)]) == 1
    assert capsys.readouterr().out == f"{bad}:1:8: NC001 comment: # why\n"


def test_main_passes_clean_file(tmp_path: Path) -> None:
    good = tmp_path / "good.py"
    good.write_text("x = 1\n")
    assert main([str(good)]) == 0


def test_main_rejects_unparsable_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    broken = tmp_path / "broken.py"
    broken.write_text("def f(:\n")
    assert main([str(broken)]) == 2
    assert "NC000 cannot parse" in capsys.readouterr().out


def test_runs_as_script(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    good = tmp_path / "good.py"
    good.write_text("x = 1\n")
    monkeypatch.setattr(sys, "argv", ["no_comments", str(good)])
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_path(str(SCRIPT), run_name="__main__")
    assert exit_info.value.code == 0
