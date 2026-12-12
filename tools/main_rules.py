import shutil
import sys
from pathlib import Path

from tools.protect import PROTECTED


def files_under(root: Path, path: str) -> dict[str, bytes]:
    target = root / path.rstrip("/")
    if target.is_file():
        return {path: target.read_bytes()}
    if not target.is_dir():
        return {}
    return {
        found.relative_to(root).as_posix(): found.read_bytes()
        for found in target.rglob("*")
        if found.is_file() and "__pycache__" not in found.parts
    }


def changed(base: Path, head: Path) -> list[str]:
    return [
        path for path in PROTECTED if files_under(base, path) != files_under(head, path)
    ]


def skip_pycache(_directory: str, names: list[str]) -> set[str]:
    return {name for name in names if name == "__pycache__"}


def overlay(base: Path, head: Path) -> None:
    for path in PROTECTED:
        source = base / path.rstrip("/")
        target = head / path.rstrip("/")
        if target.is_dir():
            shutil.rmtree(target)
        target.unlink(missing_ok=True)
        if source.is_dir():
            shutil.copytree(source, target, ignore=skip_pycache)
        elif source.is_file():
            shutil.copy2(source, target)


def main(argv: list[str]) -> int:
    command, base, head = argv
    if command == "overlay":
        overlay(Path(base), Path(head))
        return 0
    paths = changed(Path(base), Path(head))
    for path in paths:
        sys.stdout.write(f"guardrail changed: {path}\n")
    return 1 if paths else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
