import json
import sys
from pathlib import Path
from typing import cast

ROOT = Path(__file__).resolve().parents[1]
PROTECTED = (
    ".claude/",
    ".coveragerc",
    ".cursor/",
    ".githooks/",
    ".github/",
    "CLAUDE.md",
    "GUARDRAILS.md",
    "check.py",
    "mypy.ini",
    "pytest.ini",
    "ruff.toml",
    "samples/",
    "tests/test_check.py",
    "tests/test_config.py",
    "tests/test_main_rules.py",
    "tests/test_no_skips.py",
    "tests/test_no_comments.py",
    "tests/test_protect.py",
    "tests/test_samples.py",
    "tools/",
)
MESSAGE = (
    "{path} is a guardrail and only the human changes it. If a check fails, fix the "
    "code it points at. If you believe the rule itself is wrong, stop and tell the "
    "human which rule, what it flagged, and why. Do not route around this hook."
)


def is_protected(relative: str) -> bool:
    return any(
        relative == path or (path.endswith("/") and relative.startswith(path))
        for path in PROTECTED
    )


def path_verdict(path: str) -> str | None:
    resolved = (ROOT / path).resolve()
    if not resolved.is_relative_to(ROOT):
        return None
    relative = resolved.relative_to(ROOT).as_posix()
    return MESSAGE.format(path=relative) if is_protected(relative) else None


def verdict(event: dict[str, object]) -> str | None:
    args = cast("dict[str, object]", event.get("tool_input", {}))
    path = args.get("file_path") or args.get("notebook_path")
    return path_verdict(path) if isinstance(path, str) else None


def main() -> int:
    event = cast("dict[str, object]", json.load(sys.stdin))
    reason = verdict(event)
    if reason is None:
        return 0
    sys.stderr.write(f"{reason}\n")
    return 2


if __name__ == "__main__":
    sys.exit(main())
