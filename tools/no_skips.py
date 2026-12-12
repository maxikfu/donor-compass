import pytest

REASON = (
    "skipped and xfail tests are not allowed: each test must run and pass. "
    "Make it pass, delete it, or ask the human for an exception."
)


def banned(report: pytest.TestReport | pytest.CollectReport) -> list[str]:
    return [report.nodeid] if report.skipped or hasattr(report, "wasxfail") else []


def exit_status(status: int, nodeids: list[str]) -> int:
    return pytest.ExitCode.TESTS_FAILED if nodeids else status


def summary(nodeids: list[str]) -> str:
    lines = [f"BANNED {nodeid}\n" for nodeid in dict.fromkeys(nodeids, True)]
    return f"\n{REASON}\n{''.join(lines)}" if lines else ""


class NoSkips:
    def __init__(self) -> None:
        self.nodeids: list[str] = []

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        self.nodeids.extend(banned(report))

    def pytest_collectreport(self, report: pytest.CollectReport) -> None:
        self.nodeids.extend(banned(report))

    def pytest_sessionfinish(self, session: pytest.Session) -> None:
        session.exitstatus = exit_status(session.exitstatus, self.nodeids)

    def pytest_terminal_summary(
        self, terminalreporter: pytest.TerminalReporter
    ) -> None:
        terminalreporter.write(summary(self.nodeids))


def pytest_configure(config: pytest.Config) -> None:
    config.pluginmanager.register(NoSkips())
