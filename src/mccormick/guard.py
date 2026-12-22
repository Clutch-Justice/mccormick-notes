"""Guards for runs on the real notes and for sensitive output (CLAUDE.md sections 1 and 1A).

Convention, enforced by tests/test_guard.py: a script that solves, scores or tries to read the real notes is named
experiments/target_*.py, and the first statement of its main() is refuse_on_ci(...). Workflows never name one.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from .runmeta import ROOT


def on_ci() -> bool:
    return bool(os.environ.get("CI") or os.environ.get("GITHUB_ACTIONS"))


def refuse_on_ci(what: str) -> None:
    """Runner logs and artifacts of a public repository are public."""
    if on_ci():
        raise RuntimeError(f"{what} reads the real notes and must not run on CI (CLAUDE.md section 1A)")


def private_path(rel: str) -> Path:
    """Path under private/ for sensitive output. Refuses on CI, outside private/, or if git would track the file."""
    refuse_on_ci("writing to private/")
    base = (ROOT / "private").resolve()
    p = (base / rel).resolve()
    if not p.is_relative_to(base) or p == base:
        raise ValueError(f"{rel} is outside private/")
    ignored = subprocess.run(["git", "check-ignore", "-q", str(p)], cwd=ROOT).returncode == 0
    if not ignored:
        raise RuntimeError("private/ is not git-ignored; refusing to write")
    p.parent.mkdir(parents=True, exist_ok=True)
    return p
