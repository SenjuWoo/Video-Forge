"""Fail when VERSION, pyproject.toml, the package version and CHANGELOG disagree.

The four places a release bump must touch; CI runs this so a half-bump
cannot ship. Plain lines on stdout, exit 1 listing every mismatch.
"""

from __future__ import annotations

import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    found = {"VERSION": version}
    found["pyproject.toml"] = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    init = (ROOT / "src/videoforge/__init__.py").read_text(encoding="utf-8")
    match = re.search(r'^__version__ = "([^"]+)"', init, re.M)
    found["src/videoforge/__init__.py"] = match.group(1) if match else "<missing>"
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    match = re.search(r"^## ([0-9]+\.[0-9]+\.[0-9]+)", changelog, re.M)
    found["CHANGELOG.md"] = match.group(1) if match else "<missing>"
    bad = {k: v for k, v in found.items() if v != version}
    if bad:
        print(f"version mismatch: VERSION={version!r}, disagrees: {bad}")
        return 1
    print(f"versions agree: {version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
