from typing import Literal

import pytest

from tools.no_skips import REASON, banned, exit_status, summary

type Outcome = Literal["passed", "failed", "skipped"]
NODE = "tests/test_x.py::test_x"


def make_report(outcome: Outcome, *, xfail: bool = False) -> pytest.TestReport:
    location = ("tests/test_x.py", 1, "test_x")
    if xfail:
        return pytest.TestReport(NODE, location, {}, outcome, None, "call", wasxfail="")
    return pytest.TestReport(NODE, location, {}, outcome, None, "call")


@pytest.mark.parametrize("outcome", ["passed", "failed"])
def test_tests_that_ran_are_allowed(outcome: Outcome) -> None:
    assert banned(make_report(outcome)) == []


@pytest.mark.parametrize(
    ("outcome", "xfail"),
    [
        pytest.param("skipped", False, id="skipped"),
        pytest.param("skipped", True, id="xfailed"),
        pytest.param("passed", True, id="xpassed"),
    ],
)
def test_skip_and_xfail_are_banned(outcome: Outcome, *, xfail: bool) -> None:
    assert banned(make_report(outcome, xfail=xfail)) == [NODE]


def test_skipped_module_is_banned() -> None:
    assert banned(pytest.CollectReport(NODE, "skipped", None, [])) == [NODE]


def test_exit_status_fails_only_with_banned_tests() -> None:
    assert exit_status(pytest.ExitCode.OK, []) == pytest.ExitCode.OK
    assert exit_status(pytest.ExitCode.OK, [NODE]) == pytest.ExitCode.TESTS_FAILED


def test_summary_lists_each_banned_test_once() -> None:
    assert summary([]) == ""
    assert summary([NODE, NODE]) == f"\n{REASON}\nBANNED {NODE}\n"
