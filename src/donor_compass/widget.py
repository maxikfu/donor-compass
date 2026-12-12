import hashlib
import re
from pathlib import Path
from typing import cast

UI = Path(__file__).parent / "ui"
PLACEHOLDER = "/*__EXT_APPS_BUNDLE__*/"
EXPORTS = re.compile(r"export\s*\{([^}]+)\};?\s*$")


def as_global(bundle: str) -> str:
    found = EXPORTS.search(bundle)
    if found is None:
        message = "ext-apps bundle has no trailing export list"
        raise ValueError(message)
    pairs = []
    for part in cast("str", found.group(1)).split(","):
        local, _, exported = (piece.strip() for piece in part.partition(" as "))
        pairs.append(f"{exported or local}:{local}")
    return bundle[: found.start()] + "globalThis.ExtApps={" + ",".join(pairs) + "};"


def call_list_html() -> str:
    bundle = as_global((UI / "ext-apps.js").read_text(encoding="utf-8"))
    page = (UI / "call_list.html").read_text(encoding="utf-8")
    return page.replace(PLACEHOLDER, bundle)


def versioned_uri(html: str) -> str:
    digest = hashlib.sha256(html.encode("utf-8")).hexdigest()[:10]
    return f"ui://donor-compass/call-list.{digest}.html"
