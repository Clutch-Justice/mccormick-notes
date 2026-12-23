"""Phase 4 solver for simple letter ciphers: one-to-one, several symbols per letter, one-to-one plus reordered columns.

The search core is csolver.c, compiled on first use. Scores are integers: log10 probability x 1000, rounded per letter.
"""
from __future__ import annotations

import ctypes as C
import functools
import hashlib
import os
import subprocess
from typing import Dict, List, Sequence

import numpy as np

from . import VENDOR  # noqa: F401
from zodiac.lm import NgramLM

from .runmeta import ROOT, sha256_file

SRC = ROOT / "src/mccormick/csolver.c"
SCALE = 1000
LOGU = np.round(np.log((np.arange(4096) + 0.5) / 4096) * 65536).astype(np.int32)


@functools.lru_cache(maxsize=1)
def lib():
    out = ROOT / "build" / f"csolver_{sha256_file(SRC)[:16]}.so"
    if not out.exists():
        out.parent.mkdir(exist_ok=True)
        tmp = out.with_suffix(f".{os.getpid()}.tmp")
        subprocess.run(["cc", "-O2", "-shared", "-fPIC", "-o", str(tmp), str(SRC)], check=True)
        os.replace(tmp, out)
    d = C.CDLL(str(out))
    for f in ("score_text", "solve_sub", "anneal_columns", "refine_columns"):
        getattr(d, f).restype = C.c_int64
    return d


def _p(a):
    return a.ctypes.data_as(C.c_void_p)


class IntLM:
    """Letter model with integer tables."""

    def __init__(self, texts: Sequence[str], order: int):
        lm = NgramLM(order).fit(texts)
        self.order = order
        self.table = np.concatenate([np.round(t * SCALE) for t in lm.tables]).astype(np.int16)
        self.off = np.cumsum([0] + [26 ** k for k in range(1, order)]).astype(np.int64)
        self.sha256 = hashlib.sha256(self.table.tobytes()).hexdigest()

    def context(self, runs: np.ndarray) -> np.ndarray:
        """Letters available at each position (itself included): counted from the start of its run, at most order."""
        n = len(runs)
        first = np.r_[True, runs[1:] != runs[:-1]]
        start = np.maximum.accumulate(np.where(first, np.arange(n), 0))
        return np.minimum(np.arange(n) - start + 1, self.order).astype(np.uint8)

    def score(self, pt: np.ndarray, runs: np.ndarray) -> int:
        pt, ctx = np.asarray(pt).astype(np.uint8), self.context(runs)
        return lib().score_text(_p(self.table), _p(self.off), self.order, len(pt), _p(ctx), _p(pt))


def _seed(rng: np.random.Generator) -> C.c_uint64:
    return C.c_uint64(int(rng.integers(0, 2 ** 63)))


def substitution(x: np.ndarray, runs: np.ndarray, lm: IntLM, rng, cfg: Dict, injective: bool) -> Dict:
    """Independent chains, each annealed under a short-memory model (smoother, easier to search) and then finished
    under the full model from the key it reached. The best full-model score wins."""
    u, ids = np.unique(x, return_inverse=True)
    if injective and len(u) > 26:
        raise ValueError("more symbols than letters")
    ids, ctx = ids.astype(np.uint8), lm.context(runs)
    short = np.minimum(ctx, cfg["coarse"]["order"]).astype(np.uint8)
    best, best_key = None, None

    def chain(order, c, stage, warm, key):
        return lib().solve_sub(_p(lm.table), _p(lm.off), order, len(ids), _p(c), _p(ids), len(u), int(injective), 1,
                               C.c_int64(stage["steps"]), stage["t0"], stage["t1"], _p(LOGU), _seed(rng), warm, _p(key))
    for _ in range(cfg["chains"]):
        key = np.zeros(256, np.uint8)
        chain(cfg["coarse"]["order"], short, cfg["coarse"], 0, key)
        s = chain(lm.order, ctx, cfg["fine"], 1, key)
        if best is None or s > best:
            best, best_key = s, key[:len(u)].copy()
    return {"score": int(best), "key": best_key, "plain": best_key[ids]}


def column_map(plen: Sequence[int], perm: np.ndarray, by_columns: int) -> np.ndarray:
    pl, pm = np.array(plen, np.int32), np.array(perm, np.int32)
    out = np.empty(int(pl.sum()), np.int32)
    lib().column_map(_p(pl), len(pl), len(pm), _p(pm), by_columns, _p(out))
    return out


def columns(x: np.ndarray, plen: Sequence[int], lm: IntLM, rng, cfg: Dict) -> Dict:
    """One-to-one substitution plus reordered columns. Lines and marks give no word breaks here: a page is one run."""
    u, ids = np.unique(x, return_inverse=True)
    ids, pl = ids.astype(np.uint8), np.array(plen, np.int32)
    runs = np.repeat(np.arange(len(pl)), pl)
    ctx = lm.context(runs)

    def orders(todo, o):
        out = []
        for w, b in todo:
            perm = np.zeros(64, np.int32)
            v = lib().anneal_columns(_p(ids), _p(pl), len(pl), w, b, o["restarts"], C.c_int64(o["steps_per_column"] * w),
                                     o["t0"], o["t1"], _p(LOGU), _seed(rng), _p(perm))
            out.append((int(v), w, b, perm[:w].copy()))
        return sorted(out, key=lambda z: (-z[0], z[1], z[2]))
    lo, hi = cfg["widths"]
    c = orders([(w, b) for w in range(lo, hi + 1) for b in (0, 1)], cfg["order_quick"])
    c = orders([(w, b) for _, w, b, _ in c[:cfg["order_long"]["keep"]]], cfg["order_long"])
    tried = []
    for _, w, b, perm in c[:cfg["keep"]]:
        for flip in (False, True):                 # the pair statistic cannot tell an order from its reverse
            pm = (w - 1 - perm if flip else perm).astype(np.int32)
            y = ids[column_map(pl, pm, b)]
            tried.append({**substitution(y, runs, lm, rng, cfg["substitution"], True), "width": w, "by_columns": b,
                          "perm": pm, "symbols": np.unique(y)})
    best = max(tried, key=lambda z: z["score"])
    r = cfg["refine"]
    for _ in range(cfg["rounds"]):                 # alternate: improve the order for this key, then the key
        w, b, pm = best["width"], best["by_columns"], best["perm"].copy()
        full = np.zeros(256, np.uint8)
        full[best["symbols"]] = best["key"]
        s = lib().refine_columns(_p(lm.table), _p(lm.off), lm.order, _p(ctx), _p(full[ids]), _p(pl), len(pl), w, b,
                                 C.c_int64(r["steps_per_column"] * w), r["t0"], r["t1"], _p(LOGU), _seed(rng), _p(pm))
        if s <= best["score"]:
            break
        m = column_map(pl, pm, b)
        best = {**best, "score": int(s), "perm": pm, "plain": full[ids][m]}
        sub = substitution(ids[m], runs, lm, rng, cfg["substitution"], True)
        if sub["score"] > best["score"]:
            best = {**best, **sub}
    return best


def solve(kind: str, x: np.ndarray, runs: np.ndarray, page: np.ndarray, lm: IntLM, rng, cfg: Dict) -> Dict:
    if kind == "columns":
        return columns(x, [int((page == p).sum()) for p in np.unique(page)], lm, rng, cfg["columns"])
    return substitution(x, runs, lm, rng, cfg[kind], kind == "one_to_one")
