import subprocess
from pathlib import Path

import pytest

from tools.check import COVERAGE, MYPY, NO_COMMENTS, PYTEST, ROOT, RUFF, clean_env

LINT = [*RUFF, "check", "--config", "ruff.toml", "--no-cache"]
FORMAT = [*RUFF, "format", "--config", "ruff.toml", "--no-cache", "--check"]
MYPY_BYPASS = [*MYPY, "--ignore-missing-imports"]
SAMPLES = "samples/bad"
TOOLS = {
    "comments": NO_COMMENTS,
    "mypy": MYPY,
    "mypy-bypass": MYPY_BYPASS,
    "pytest": PYTEST,
    "lint": LINT,
    "format": FORMAT,
}

CASES = [
    ("comments", "comments/docstring.py", 1, ["2:5: NC002"]),
    ("comments", "comments/fstring_comment.py", 1, ["1:10: NC001"]),
    ("comments", "comments/type_ignore.py", 1, ["NC001 comment: # type: ignore"]),
    ("comments", "comments/unparsable.py", 2, ["NC000 cannot parse"]),
    ("mypy", "mypy/alias_any.py", 1, ["[explicit-any]"]),
    ("mypy", "mypy/decorated_any.py", 1, ["Type of decorated function contains"]),
    ("mypy", "mypy/json_any.py", 1, ['Expression has type "Any"']),
    ("mypy", "mypy/unresolved_import.py", 1, ["[import-not-found]"]),
    ("mypy-bypass", "mypy/unresolved_import.py", 1, ["[no-any-unimported]"]),
    ("mypy", "mypy/untyped_def.py", 1, ["[no-untyped-def]"]),
    ("pytest", "pytest/test_warns.py", 1, ["DeprecationWarning: old api"]),
    ("pytest", "pytest/test_unknown_marker.py", 2, ["'slwo' not found in `markers`"]),
    (
        "pytest",
        "pytest/test_skips.py",
        1,
        [
            "skipped and xfail tests are not allowed",
            "BANNED samples/bad/pytest/test_skips.py::test_skip_mark",
            "BANNED samples/bad/pytest/test_skips.py::test_skipif_mark",
            "BANNED samples/bad/pytest/test_skips.py::test_xfail_mark",
            "BANNED samples/bad/pytest/test_skips.py::test_xpass_mark",
            "BANNED samples/bad/pytest/test_skips.py::test_skip_call",
            "BANNED samples/bad/pytest/test_skips.py::test_xfail_call",
            "BANNED samples/bad/pytest/test_skips.py::test_importorskip_call",
            "BANNED samples/bad/pytest/test_skips.py::test_unittest_skip",
        ],
    ),
    (
        "pytest",
        "pytest/test_module_skip.py",
        1,
        ["BANNED samples/bad/pytest/test_module_skip.py"],
    ),
    ("lint", "ruff/ann401.py", 1, ["ANN401"]),
    ("lint", "ruff/bare_fixture.py", 1, ["PT001 [*] Use `@pytest.fixture()`"]),
    ("lint", "ruff/blanket_noqa.py", 1, ["PGH004"]),
    ("lint", "ruff/no_type_check.py", 1, ["TID251 `typing.no_type_check`"]),
    ("lint", "ruff/old_syntax.py", 1, ["UP040", "UP046"]),
    ("lint", "ruff/type_checking_guard.py", 1, ["TID251 `typing.TYPE_CHECKING`"]),
    ("lint", "ruff/undefined_name.py", 1, ["F401", "F821"]),
    ("format", "ruff/unformatted.py", 1, ["1 file would be reformatted"]),
]


def run(command: list[str], env: dict[str, str] | None = None) -> tuple[int, str]:
    result = subprocess.run(
        command,
        cwd=ROOT,
        env=env or clean_env(),
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode, result.stdout + result.stderr


@pytest.mark.parametrize(
    ("tool", "sample", "code", "expected"),
    [pytest.param(*case, id=f"{case[0]}:{case[1]}") for case in CASES],
)
def test_sample_is_rejected(
    tool: str, sample: str, code: int, expected: list[str]
) -> None:
    status, output = run([*TOOLS[tool], f"{SAMPLES}/{sample}"])
    assert status == code, output
    for text in expected:
        assert text in output, output


def test_misspelled_config_key_is_rejected() -> None:
    status, output = run([*PYTEST, "-o", "testpath=tests", "--collect-only"])
    assert status == 4, output
    assert "ERROR: Unknown config option: testpath" in output


def test_partial_branch_fails_coverage(tmp_path: Path) -> None:
    env = {**clean_env(), "COVERAGE_FILE": str(tmp_path / "coverage.db")}
    folder = f"{SAMPLES}/pytest"
    run(
        [
            *COVERAGE,
            "run",
            "--rcfile=.coveragerc",
            f"--source={folder}",
            "-m",
            *PYTEST[2:],
            f"{folder}/test_partial_branch.py",
        ],
        env,
    )
    status, output = run(
        [
            *COVERAGE,
            "report",
            "--rcfile=.coveragerc",
            f"--include={folder}/partial_branch.py",
        ],
        env,
    )
    assert status == 2, output
    assert "2->4" in output
    assert "total of 83 is less than fail-under=100" in output


def test_every_sample_has_a_case() -> None:
    on_disk = {
        path.relative_to(ROOT / SAMPLES).as_posix()
        for path in (ROOT / SAMPLES).rglob("*.py")
    }
    covered = {sample for _, sample, _, _ in CASES}
    covered.update({"pytest/partial_branch.py", "pytest/test_partial_branch.py"})
    assert covered == on_disk
