import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Workspace:
    root: Path
    model: Path

    @property
    def inbox(self) -> Path:
        return self.root / "Drop exports here"

    @property
    def loaded(self) -> Path:
        return self.root / "Loaded"

    @property
    def failed(self) -> Path:
        return self.root / "Couldn't load"

    @property
    def reports(self) -> Path:
        return self.root / "Reports"

    @property
    def database(self) -> Path:
        return self.root / ".data" / "donors.duckdb"

    def prepare(self) -> None:
        for folder in (
            self.inbox,
            self.loaded,
            self.failed,
            self.reports,
            self.database.parent,
        ):
            folder.mkdir(parents=True, exist_ok=True)


def from_environment(environment: dict[str, str]) -> Workspace:
    root = Path(environment.get("DONOR_COMPASS_HOME", "var"))
    model = Path(environment.get("DONOR_COMPASS_MODEL", "config/model_config.json"))
    return Workspace(root, model)


def current() -> Workspace:
    return from_environment(dict(os.environ))
