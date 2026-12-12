import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CODE_DIRS = ("src/", "tests/", "tools/")
ENTRY = "check.py"
SAMPLES = "samples/"
STRIPPED_ENV = ("PYTEST_", "COVERAGE_", "RUFF_", "MYPY")

PYTHON = sys.executable
RUFF = [PYTHON, "-m", "ruff"]
MYPY = [PYTHON, "-m", "mypy", "--config-file", "mypy.ini"]
PYTEST = [
    PYTHON,
    "-m",
    "pytest",
    "-c",
    "pytest.ini",
    "-p",
    "no:cacheprovider",
    "--disable-plugin-autoload",
    "-p",
    "tools.no_skips",
]
COVERAGE = [PYTHON, "-m", "coverage"]
NO_COMMENTS = [PYTHON, "tools/no_comments.py"]
GUARD_TESTS = ["tests/test_samples.py", "tests/test_config.py"]

Steps = list[list[str]]


def clean_env() -> dict[str, str]:
    return {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(STRIPPED_ENV)
    }


def git_lines(*args: str) -> list[str]:
    result = subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, check=True
    )
    return result.stdout.splitlines()


def repo_files() -> list[str]:
    listed = git_lines("ls-files", "--cached", "--others", "--exclude-standard")
    deleted = set(git_lines("ls-files", "--deleted"))
    return sorted(set(listed) - deleted)


def layout_problems(files: list[str]) -> list[str]:
    return [
        f"{name}: Python file outside {', '.join(CODE_DIRS)} or {ENTRY}"
        for name in files
        if name.endswith(".py")
        and name != ENTRY
        and not name.startswith((*CODE_DIRS, SAMPLES))
    ]


def conftest_problems(files: list[str]) -> list[str]:
    return [
        f"{name}: conftest.py can change how pytest runs the guard tests"
        for name in files
        if Path(name).name == "conftest.py"
    ]


def is_python_shebang(path: Path) -> bool:
    line = path.read_bytes().split(b"\n", 1)[0]
    return line.startswith(b"#!") and b"python" in line


def shebang_problems(root: Path, files: list[str]) -> list[str]:
    return [
        f"{name}: Python shebang in a file without .py, so no checker reads it"
        for name in files
        if not name.endswith(".py") and is_python_shebang(root / name)
    ]


def ignored_problems() -> list[str]:
    return [
        f"{name}: tracked even though .gitignore excludes it"
        for name in git_lines("ls-files", "--cached", "--ignored", "--exclude-standard")
    ]


def commands(files: list[str]) -> Steps:
    code = [
        name for name in files if name.endswith(".py") and not name.startswith(SAMPLES)
    ]
    return [
        [*RUFF, "check", "--config", "ruff.toml", "--no-cache", "."],
        [*RUFF, "format", "--config", "ruff.toml", "--no-cache", "--check", "."],
        MYPY,
        [*NO_COMMENTS, *code],
        [*PYTEST, *GUARD_TESTS],
        [*COVERAGE, "run", "--rcfile=.coveragerc", "-m", *PYTEST[2:]],
        [*COVERAGE, "report", "--rcfile=.coveragerc"],
    ]


def report(problems: list[str]) -> int:
    for problem in problems:
        sys.stdout.write(f"{problem}\n")
    return 1 if problems else 0


def run_steps(steps: Steps) -> int:
    failed = [
        step
        for step in steps
        if subprocess.run(step, cwd=ROOT, env=clean_env(), check=False).returncode
    ]
    for step in failed:
        sys.stdout.write(f"FAILED: {' '.join(step)}\n")
    return 1 if failed else 0


def main(run: Callable[[Steps], int] = run_steps) -> int:
    files = repo_files()
    problems = [
        *layout_problems(files),
        *conftest_problems(files),
        *shebang_problems(ROOT, files),
        *ignored_problems(),
    ]
    return max(report(problems), run(commands(files)))
