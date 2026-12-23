"""Known-answer ciphers and decoys for the simple-letter-cipher test (Phase 4). Nothing here reads the notes' content
except their layout and, for the shuffles C2 and C3, their characters in shuffled order."""
from __future__ import annotations

from typing import Dict, List, Tuple

import numpy as np

from . import families as F
from .structure import CODE, Layout

KINDS = ["one_to_one", "homophonic", "columns"]
SHUFFLES = ["C2", "C3"]
DECOYS = SHUFFLES + F.C4


def pool(role: str, words: Dict, cfg: Dict) -> List[str]:
    """Brown files split by last digit into model, decoy, development and gate files; no file has two roles."""
    return [f for f in sorted(words) if int(f[-1]) in cfg["file_roles"][role]]


def view(kind: str, L: Layout, code: np.ndarray | None = None) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(symbols, runs, page) that the solver sees. Digits are cipher symbols only in the homophonic kind; otherwise
    they are dropped and break a run."""
    x = L.code if code is None else code
    if kind == "homophonic":
        return x, L.run, L.page
    keep = L.code < 26
    runs = np.cumsum(np.r_[True, (L.run[1:] != L.run[:-1]) | ~keep[1:] | ~keep[:-1]])
    return x[keep], runs[keep], L.page[keep]


def plaintext(kind: str, L: Layout, plan: Dict, genre: str, fid: str, rng) -> np.ndarray:
    path, sha = plan["corpus"]["file"], plan["corpus"]["sha256"]
    words = F.forms(path, sha, fid, "none")
    if kind == "columns":                       # a page is one stream of words
        n = int((L.code < 26).sum())
        flat = Layout(np.ones(n, int), np.zeros(n, int), {}, {}, np.zeros(n, int))
        return F.fill(flat, np.zeros(n, bool), words, genre, rng)
    hold = np.zeros(L.n, bool) if kind == "homophonic" else L.code >= 26
    out = F.fill(L, hold, words, genre, rng)
    return out if kind == "homophonic" else out[~hold]


def encipher(kind: str, pt: np.ndarray, L: Layout, rng, cfg: Dict) -> Tuple[np.ndarray, np.ndarray]:
    """(cipher symbols, map): letter i of the plaintext is written as symbol number map[i]."""
    same = np.arange(len(pt))
    if kind == "homophonic":
        return F.homophonic(pt, len(np.unique(L.code)), rng), same
    y = rng.permutation(26)[pt]
    if kind == "one_to_one":
        return y, same
    from .solver import column_map
    page = L.page[L.code < 26]
    w = int(rng.integers(cfg["columns"]["widths"][0], cfg["columns"]["widths"][1] + 1))
    m = column_map([int((page == p).sum()) for p in np.unique(page)], rng.permutation(w), int(rng.integers(2)))
    out = np.empty_like(y)
    out[m] = y
    return out, m


def misread(x: np.ndarray, rate: float, rng) -> np.ndarray:
    """A share `rate` of the symbols replaced by another symbol of the same text (reading errors)."""
    out = x.copy()
    hit = np.flatnonzero(rng.random(len(x)) < rate)
    out[hit] = rng.choice(np.unique(x), size=len(hit))
    return out


def known_answer(kind: str, L: Layout, plan: Dict, cfg: Dict, genre: str, fid: str, noise: float, rng):
    """(cipher symbols, runs, page, runs of the plaintext, truth). With reading errors the truth is what the true key
    gives on the misread text, which is what the search has to match."""
    _, runs, page = view(kind, L)
    pt = plaintext(kind, L, plan, genre, fid, rng)
    x, m = encipher(kind, pt, L, rng, cfg)
    key = dict(zip(x[m].tolist(), pt.tolist()))
    y = misread(x, noise, rng) if noise else x
    return y, runs, page, (page if kind == "columns" else runs), np.array([key[v] for v in y[m].tolist()])


def decoy(name: str, kind: str, L: Layout, plan: Dict, cfg: Dict, rng) -> np.ndarray:
    """Symbols of one decoy as the solver sees them."""
    if name in SHUFFLES:
        code = F.shuffle(name, L.code, L.page, rng)
        if kind == "homophonic":
            return code
        return code[code < 26]                  # same number of letters on each page
    _, strength, genre = name.split("_")
    path, sha = plan["corpus"]["file"], plan["corpus"]["sha256"]
    files = pool("decoy", F.brown_words(path, sha), cfg)
    fid = files[int(rng.integers(len(files)))]
    digit = L.code >= 26
    x = F.fill(L, digit, F.forms(path, sha, fid, strength), genre, rng)
    return x if kind == "homophonic" else x[~digit]


__all__ = ["CODE", "KINDS", "DECOYS", "pool", "view", "known_answer", "decoy"]
