"""Splitting a control run into matrix jobs and merging the pieces (adapted from vendored amend4_step2.py)."""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Dict, Iterable, List, Sequence, Tuple

import numpy as np


def rng_for(seed: int, kinds: Sequence[str], kind: str, replicate: int) -> np.random.Generator:
    """Each replicate has its own stream, so results do not depend on how work is split."""
    return np.random.default_rng([seed, list(kinds).index(kind), replicate])


def part_range(n: int, part: int, parts: int) -> range:
    if not 0 <= part < parts:
        raise ValueError(f"part {part} of {parts}")
    return range(part * n // parts, (part + 1) * n // parts)


def plan(replicates: Dict[str, int], cpu_seconds: Dict[str, float], workers: int, max_job_hours: float,
         safety: float) -> Dict:
    """Matrix sized so that every job's expected duration stays under max_job_hours, with its cost estimate."""
    jobs, cpu = [], 0.0
    for kind, n in replicates.items():
        total = n * cpu_seconds[kind] * safety
        cpu += total
        parts = max(1, math.ceil(total / workers / 3600 / max_job_hours))
        jobs += [{"kind": kind, "part": p, "parts": parts} for p in range(parts)]
    return {"include": jobs, "cpu_hours": cpu / 3600, "job_hours_total": cpu / 3600 / workers}


def merge(files: Iterable[Path], replicates: Dict[str, int], seed: int) -> Tuple[Dict[str, List[Dict]], List[str], List[str]]:
    """Rows by kind in replicate order, problems found, commits. Usable only if `problems` is empty: every replicate
    present exactly once, all chunks complete, from one clean commit, one seed and one config."""
    rows: Dict[str, Dict[int, Dict]] = {k: {} for k in replicates}
    problems: List[str] = []
    commits, seeds, configs = set(), set(), set()
    for f in sorted(files):
        d = json.loads(Path(f).read_text())
        m, r = d["meta"], d["result"]
        commits.add(m["git"]["commit"])
        seeds.add(m["seed"])
        configs.add(m["config_hash"])
        if m["git"]["dirty"]:
            problems.append(f"{Path(f).name}: dirty checkout")
        if m["status"] != "complete":
            problems.append(f"{Path(f).name}: status {m['status']}")
            continue
        if r["kind"] not in rows:
            problems.append(f"{Path(f).name}: unexpected kind {r['kind']}")
            continue
        for row in r["rows"]:
            if row["r"] in rows[r["kind"]]:
                problems.append(f"{r['kind']} replicate {row['r']} duplicated")
            rows[r["kind"]][row["r"]] = row
    if len(commits) != 1:
        problems.append(f"chunks from {len(commits)} commits")
    if len(configs) != 1:
        problems.append(f"chunks from {len(configs)} configs")
    if seeds != {seed}:
        problems.append(f"seeds {sorted(seeds)} != {seed}")
    for kind, n in replicates.items():
        missing, extra = set(range(n)) - set(rows[kind]), set(rows[kind]) - set(range(n))
        if missing or extra:
            problems.append(f"{kind}: {len(missing)} missing, {len(extra)} unexpected")
    return {k: [v[i] for i in sorted(v)] for k, v in rows.items()}, problems, sorted(commits)
