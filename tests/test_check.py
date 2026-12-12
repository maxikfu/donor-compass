import sys
from pathlib import Path

import pytest

from tools import check

ROOT_FILES = [
    "README.md",
    "check.py",
    "samples/bad/x.py",
    "src/app/example.py",
    "tests/test_example.py",
    "tools/check.py",
]


def test_layout_accepts_known_places() -> None:
    assert check.layout_problems(ROOT_FILES) == []


def test_layout_rejects_python_outside_known_places() -> None:
    assert check.layout_problems(["scripts/run.py"]) == [
        "scripts/run.py: Python file outside src/, tests/, tools/ or check.py"
    ]


def test_conftest_is_rejected_anywhere() -> None:
    files = ["tests/conftest.py", "src/app/conftest.py", "tests/test_example.py"]
    reason = ": conftest.py can change how pytest runs the guard tests"
    assert check.conftest_problems(files) == [
        f"tests/conftest.py{reason}",
        f"src/app/conftest.py{reason}",
    ]


def test_shebang_rejected_only_without_py(tmp_path: Path) -> None:
    (tmp_path / "run").write_text("#!/usr/bin/env python3\nprint(1)\n")
    (tmp_path / "hook").write_text("#!/bin/sh\nexit 0\n")
    (tmp_path / "notes.txt").write_text("python\n")
    (tmp_path / "ok.py").write_text("#!/usr/bin/env python3\n")
    files = ["run", "hook", "notes.txt", "ok.py"]
    assert check.shebang_problems(tmp_path, files) == [
        "run: Python shebang in a file without .py, so no checker reads it"
    ]


def test_repo_is_clean() -> None:
    assert check.ignored_problems() == []
    assert "check.py" in check.repo_files()


def test_clean_env_drops_tool_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PYTEST_ADDOPTS", "-o filterwarnings=ignore")
    monkeypatch.setenv("COVERAGE_RCFILE", "/dev/null")
    monkeypatch.setenv("RUFF_OUTPUT_FORMAT", "json")
    monkeypatch.setenv("MYPYPATH", "elsewhere")
    env = check.clean_env()
    assert "PATH" in env
    assert not [key for key in env if key.startswith(check.STRIPPED_ENV)]


def test_commands_pin_configs_and_skip_samples() -> None:
    python = sys.executable
    files = ["check.py", "samples/bad/x.py", "tools/check.py", "uv.lock"]
    assert check.commands(files) == [
        [python, "-m", "ruff", "check", "--config", "ruff.toml", "--no-cache", "."],
        [
            python,
            "-m",
            "ruff",
            "format",
            "--config",
            "ruff.toml",
            "--no-cache",
            "--check",
            ".",
        ],
        [python, "-m", "mypy", "--config-file", "mypy.ini"],
        [python, "tools/no_comments.py", "check.py", "tools/check.py"],
        [
            python,
            "-m",
            "pytest",
            "-c",
            "pytest.ini",
            "-p",
            "no:cacheprovider",
            "--disable-plugin-autoload",
            "-p",
            "tools.no_skips",
            "tests/test_samples.py",
            "tests/test_config.py",
        ],
        [
            python,
            "-m",
            "coverage",
            "run",
            "--rcfile=.coveragerc",
            "-m",
            "pytest",
            "-c",
            "pytest.ini",
            "-p",
            "no:cacheprovider",
            "--disable-plugin-autoload",
            "-p",
            "tools.no_skips",
        ],
        [python, "-m", "coverage", "report", "--rcfile=.coveragerc"],
    ]


def test_report() -> None:
    assert check.report([]) == 0
    assert check.report(["bad"]) == 1


def test_run_steps_runs_all_and_reports_failures(
    capsys: pytest.CaptureFixture[str],
) -> None:
    passing = [sys.executable, "-c", "pass"]
    failing = [sys.executable, "-c", "raise SystemExit(3)"]
    assert check.run_steps([passing]) == 0
    assert check.run_steps([failing, passing]) == 1
    assert capsys.readouterr().out.count("FAILED:") == 1


def test_main_combines_problems_and_steps() -> None:
    seen: list[list[list[str]]] = []

    def fake_run(steps: list[list[str]]) -> int:
        seen.append(steps)
        return 1

    assert check.main(fake_run) == 1
    assert seen[0][2] == check.MYPY


def test_entry_point_only_calls_main() -> None:
    entry = check.ROOT / "check.py"
    assert entry.read_text() == (
        "import sys\n\nfrom tools.check import main\n\nsys.exit(main())\n"
    )
