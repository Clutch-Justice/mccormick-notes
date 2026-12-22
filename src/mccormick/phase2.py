"""Phase 2: readings, reference distributions and the omnibus test (configs/phase2/plan.yaml)."""
from __future__ import annotations

import json
from typing import Dict, List, Tuple

import numpy as np

from .runmeta import ROOT, load_config, sha256_file
from .structure import MEASURES, layout

PLAN = ROOT / "configs/phase2/plan.yaml"
PLAN_SHA256 = "2eb27233490a1bec4ecd01214493b3711b7ca21614d646996ef853042638898f"
AMENDMENTS: List[Tuple[str, str]] = []
TOP = 100


def load_plan() -> Dict:
    if sha256_file(PLAN) != PLAN_SHA256:
        raise RuntimeError("the frozen Phase 2 plan changed; use a dated amendment")
    plan = load_config(PLAN)
    plan["date"] = str(plan["date"])      # YAML reads it as a date, which JSON cannot store
    return plan


def readings(plan: Dict) -> List[Tuple[str, List[Tuple[str, str]]]]:
    """(name, lines) for the four frozen variants, then the sampled readings of the reconciled variant."""
    frozen = json.loads((ROOT / "transcriptions/FROZEN.json").read_text())["sha256"]
    docs = {}
    for v in plan["readings"]["frozen"]:
        rel = f"transcriptions/{v}.json"
        if sha256_file(ROOT / rel) != frozen[rel]:
            raise RuntimeError(f"{rel} differs from the frozen version")
        docs[v] = json.loads((ROOT / rel).read_text())["lines"]
    out = [(v, [(x["line"], x["sequence"]) for x in d]) for v, d in docs.items()]
    for k in range(plan["readings"]["sampled"]):
        rng = np.random.default_rng([plan["seed"], 1, k])
        out.append((f"sample{k:03d}", [(x["line"], "".join(c["options"][int(rng.integers(len(c["options"])))]
                                                         for c in x["cells"])) for x in docs["reconciled"]]))
    return out


def z(v: np.ndarray, mean: np.ndarray, sd: np.ndarray) -> np.ndarray:
    """z against a family; a measure the family holds constant is skipped (0)."""
    ok = sd > 1e-9
    return np.where(ok, (v - mean) / np.where(ok, sd, 1), 0.0)


def reference(M: np.ndarray) -> Dict:
    """Summary of a family's measures that is enough to test one text: means, sds and the largest statistics."""
    mean, sd = M.mean(0), M.std(0, ddof=1)
    T = np.sort(np.abs(z(M, mean, sd)).max(1))[::-1]
    return {"n": len(M), "mean": mean.tolist(), "sd": sd.tolist(), "top": T[:TOP].tolist(),
            "grid": np.quantile(T, np.linspace(0, 1, 101)).tolist()}


def p_value(t: float, ref: Dict) -> float:
    """(1 + decoys at least as extreme) / (n + 1): exact among the stored largest values, otherwise from the grid."""
    n, top = ref["n"], np.array(ref["top"])
    if n <= len(top) or t > top[-1]:
        return (1 + int((top >= t).sum())) / (n + 1)
    share = 1 - np.interp(t, ref["grid"], np.linspace(0, 1, 101))
    return max((1 + share * n) / (n + 1), (1 + len(top)) / (n + 1))


def test(v: np.ndarray, ref: Dict) -> Dict:
    s = z(np.asarray(v), np.array(ref["mean"]), np.array(ref["sd"]))
    t = float(np.abs(s).max())
    return {"T": t, "p": p_value(t, ref), "z": dict(zip(MEASURES, s.tolist()))}


def threshold(plan: Dict) -> float:
    from .families import FAMILIES
    return plan["test"]["alpha"] / len(FAMILIES)


__all__ = ["layout", "load_plan", "readings", "reference", "test", "p_value", "threshold"]
