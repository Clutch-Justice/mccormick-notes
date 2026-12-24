"""Reports from result files only: claims are resolved by the vendored code, then substituted into templates.

A template may not contain a bare digit outside a claim placeholder {ID}, a `code span` or a <!-- comment -->, so a
number typed by hand stops the report. Classification rules are written in Phase 4; Zodiac's are not used.
"""
from __future__ import annotations

import csv
import json
import math
import re
from pathlib import Path
from typing import Dict, List

from . import VENDOR  # noqa: F401
from zodiac.phase9 import build_claims as _build_claims, fmt, reduce_vals, resolve  # noqa: F401

PLACEHOLDER = re.compile(r"\{([A-Z][0-9]+-[0-9]+)\}")
# "Phase N", "Section N(A)", "page N", "HN"/"CN" hypothesis and control names, and heading ordinals are names, not results
_NAMES = re.compile(r"`[^`]*`|<!--.*?-->|\b(?:[Pp]hases?|[Ss]ections?|[Pp]ages?) \d+[A-Z]?\b|\b[HC]\d\b", re.S)


def build_claims(root: Path, spec: List[Dict]) -> Dict[str, Dict]:
    """The vendored claims plus the format `ceil`, for amounts that are needed and must not be rounded down."""
    up = {c["id"] for c in spec if c.get("fmt") == "ceil"}
    out = _build_claims(root, [{**c, "fmt": "raw"} if c["id"] in up else c for c in spec])
    for k in up:
        out[k]["text"] = str(math.ceil(float(out[k]["text"])))
    return out


def render(template: str, claims: Dict[str, Dict]) -> tuple[str, List[str]]:
    typed = re.findall(r"\S*\d\S*", _NAMES.sub("", PLACEHOLDER.sub("", template)))
    if typed:
        raise ValueError(f"numbers typed into the template: {typed[:5]}")
    used: List[str] = []

    def sub(m):
        if m.group(1) not in claims:
            raise KeyError(f"unresolved placeholder {m.group(1)}")
        used.append(m.group(1))
        return claims[m.group(1)]["text"]
    return PLACEHOLDER.sub(sub, template), used


def write_claims_ledger(path: Path, claims: Dict[str, Dict], used_in: Dict[str, List[str]]) -> None:
    with open(path, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["claim_id", "label", "statement", "value", "source_file", "json_path", "reduce",
                    "producing_experiment", "producing_config", "result_git_commit", "used_in"])
        for k, c in claims.items():
            w.writerow([k, c["label"], c["statement"], c["text"], ";".join(c["files"]),
                        json.dumps(c["path"]) if c["path"] else "", c["reduce"] or "", c.get("experiment", ""),
                        c.get("config_file", ""), c.get("commit", ""), ";".join(used_in.get(k, []))])
