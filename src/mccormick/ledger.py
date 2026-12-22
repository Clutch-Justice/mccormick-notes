"""Append-only trial ledger (registers/trial_ledger.csv). Adapted from vendored zodiac/ledger.py.

Every run gets a row. The `cipher` column holds what was run on: a target (TARGETS: page1, page2, both) or a control
name starting with "control:". A target configuration is (cipher, parameters_hash,
transcription_variant), as Project Zodiac finding R-06 requires; its first row has
counts_toward_denominator = 1 and identical re-runs have 0. Control rows are always 0: they are not comparisons
against the notes, so they must not enter the multiple-comparison correction. The denominator is `denominator()`.
"""
from __future__ import annotations

import csv
import os
from pathlib import Path
from typing import Dict, List, Set, Tuple

from .runmeta import ROOT

LEDGER = ROOT / "registers" / "trial_ledger.csv"
FIELDS = ["trial_id", "timestamp", "phase", "cipher", "method", "parameters_hash",
          "transcription_variant", "corpus", "seed", "git_commit", "result_file", "status",
          "counts_toward_denominator"]


TARGETS = ("page1", "page2", "both")


def is_target(r: Dict[str, str]) -> bool:
    if r["cipher"] in TARGETS:
        return True
    if r["cipher"].startswith("control:"):
        return False
    raise ValueError(f"cipher column must be one of {TARGETS} or start with 'control:', got {r['cipher']!r}")


def read_rows(path: Path = LEDGER) -> List[Dict[str, str]]:
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def _config_key(r: Dict[str, str]) -> Tuple[str, str, str]:
    return (r["cipher"], r["parameters_hash"], r["transcription_variant"])


def counted_configs(rows: List[Dict[str, str]]) -> Set[Tuple[str, str, str]]:
    return {_config_key(r) for r in rows if r.get("counts_toward_denominator") == "1"}


def denominator(rows: List[Dict[str, str]]) -> int:
    """Number of distinct configurations run against targets (the multiple-comparison denominator)."""
    return sum(r["counts_toward_denominator"] == "1" for r in rows)


def validate(rows: List[Dict[str, str]]) -> None:
    """Each distinct configuration must be counted exactly once."""
    seen: Set[Tuple[str, str, str]] = set()
    for r in rows:
        k = _config_key(r)
        flag = r.get("counts_toward_denominator")
        if flag not in ("0", "1"):
            raise ValueError(f"{r['trial_id']}: counts_toward_denominator must be 0 or 1")
        if not is_target(r):
            if flag != "0":
                raise ValueError(f"{r['trial_id']}: control rows must not count")
            continue
        if flag == "1" and k in seen:
            raise ValueError(f"{r['trial_id']}: configuration {k} already counted")
        if flag == "0" and k not in seen:
            raise ValueError(f"{r['trial_id']}: first run of configuration {k} must count")
        seen.add(k)


def append(rows: List[Dict[str, str]], path: Path = LEDGER) -> None:
    """Append rows. counts_toward_denominator is computed if absent and checked if present."""
    existing = read_rows(path)
    ids = {r["trial_id"] for r in existing}
    # Phase 8 replication: a re-run of an existing configuration
    # gets a distinct trial_id via this suffix; it still counts 0 toward the denominator (same configuration).
    suffix = os.environ.get("MCCORMICK_TRIAL_ID_SUFFIX", "")
    if suffix:
        rows = [{**r, "trial_id": r["trial_id"] + suffix} for r in rows]
    counted = counted_configs(existing)
    out = []
    for r in rows:
        r = dict(r)
        if r.get("trial_id") in ids:
            raise ValueError(f"duplicate trial_id {r['trial_id']}; ledger is append-only")
        missing = set(FIELDS) - set(r) - {"counts_toward_denominator"}
        if missing:
            raise ValueError(f"ledger row missing {missing}")
        expected = "1" if is_target(r) and _config_key(r) not in counted else "0"
        given = r.get("counts_toward_denominator")
        if given is not None and str(given) != expected:
            raise ValueError(f"{r['trial_id']}: counts_toward_denominator={given}, expected {expected}")
        r["counts_toward_denominator"] = expected
        if is_target(r):
            counted.add(_config_key(r))
        ids.add(r["trial_id"])
        out.append(r)
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        for r in out:
            w.writerow({k: r[k] for k in FIELDS})
