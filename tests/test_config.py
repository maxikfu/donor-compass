import configparser
import tomllib
from typing import cast

from tools.check import ROOT

PYTEST_INI = {
    "pytest": {
        "testpaths": "tests",
        "addopts": "-ra",
        "strict_markers": "true",
        "strict_config": "true",
        "filterwarnings": "error",
    },
}
COVERAGERC = {
    "run": {"branch": "true", "source": "src, tools"},
    "report": {"fail_under": "100", "show_missing": "true"},
}
MYPY_INI = {
    "mypy": {
        "files": "src, tests, tools, check.py",
        "strict": "True",
        "disallow_any_explicit": "True",
        "disallow_any_expr": "True",
        "disallow_any_decorated": "True",
        "disallow_any_unimported": "True",
    },
}
RUFF_TOML = {
    "target-version": "py314",
    "extend-exclude": ["samples"],
    "lint": {
        "select": ["ALL"],
        "ignore": ["COM812", "CPY001", "D", "TC001", "TC002", "TC003"],
        "per-file-ignores": {
            "tests/**": ["S101", "PLR2004"],
            "tools/check.py": ["S603", "S607"],
            "tests/test_samples.py": ["S603"],
        },
        "flake8-pytest-style": {"fixture-parentheses": True},
        "flake8-tidy-imports": {
            "banned-api": {
                "typing.no_type_check": {
                    "msg": "turns off type checking for the function",
                },
                "typing.TYPE_CHECKING": {
                    "msg": "code under it is skipped at runtime or by mypy",
                },
            },
        },
    },
}


def read_ini(name: str) -> dict[str, dict[str, str]]:
    parser = configparser.ConfigParser()
    parser.read_string((ROOT / name).read_text())
    return {section: dict(parser[section]) for section in parser.sections()}


def test_pytest_config_is_pinned() -> None:
    assert read_ini("pytest.ini") == PYTEST_INI


def test_coverage_config_is_pinned() -> None:
    assert read_ini(".coveragerc") == COVERAGERC


def test_mypy_config_is_pinned() -> None:
    assert read_ini("mypy.ini") == MYPY_INI


def test_ruff_config_is_pinned() -> None:
    text = (ROOT / "ruff.toml").read_text()
    assert cast("dict[str, object]", tomllib.loads(text)) == RUFF_TOML


def test_pyproject_holds_no_tool_config() -> None:
    text = (ROOT / "pyproject.toml").read_text()
    assert "tool" not in cast("dict[str, object]", tomllib.loads(text))
