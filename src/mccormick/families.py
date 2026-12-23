"""Phase 2 decoy families C1 to C5 (configs/phase2/plan.yaml)."""
from __future__ import annotations

import functools
import re
import zipfile
from pathlib import Path
from typing import Dict, List

import numpy as np

from .runmeta import ROOT, sha256_file
from .structure import CODE, Layout

C4 = [f"C4_{s}_{g}" for s in ("light", "skeleton", "strong") for g in ("running", "list")]
C5 = [f"C5_{s}_{g}" for s in ("mono", "homophonic") for g in ("running", "list")]
SHUFFLES = ["C1", "C2", "C3"]
FAMILIES = SHUFFLES + C4 + C5


# ---------------------------------------------------------------- shuffles of a reading

def pair_shuffle(x: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Uniform shuffle of x keeping the first and last characters and every adjacent-pair count (Altschul-Erickson)."""
    x = [int(v) for v in x]
    nxt: Dict[int, List[int]] = {}
    for a, b in zip(x, x[1:]):
        nxt.setdefault(a, []).append(b)
    end = x[-1]
    while True:                                   # last exits must lead every character to the end
        last = {a: int(rng.integers(len(v))) for a, v in nxt.items() if a != end}
        ok = True
        for a in last:
            seen, c = set(), a
            while c != end and c not in seen:
                seen.add(c)
                c = nxt[c][last[c]]
            if c != end:
                ok = False
                break
        if ok:
            break
    order = {}
    for a, v in nxt.items():
        if a == end:
            order[a] = [v[i] for i in rng.permutation(len(v))]
        else:
            rest = v[:last[a]] + v[last[a] + 1:]
            order[a] = [rest[i] for i in rng.permutation(len(rest))] + [v[last[a]]]
    out, pos = [x[0]], dict.fromkeys(order, 0)
    while len(out) < len(x):
        a = out[-1]
        out.append(order[a][pos[a]])
        pos[a] += 1
    return np.array(out)


def shuffle(family: str, code: np.ndarray, page: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    if family == "C1":
        return rng.choice(np.unique(code), size=len(code))
    f = rng.permutation if family == "C2" else (lambda v: pair_shuffle(v, rng))
    return np.concatenate([f(code[page == p]) for p in (1, 2) if (page == p).any()])


# ---------------------------------------------------------------- English

@functools.lru_cache(maxsize=1)
def brown_words(path: str, sha: str) -> Dict[str, List[str]]:
    p = ROOT / path
    if sha256_file(p) != sha:
        raise RuntimeError("Brown corpus hash mismatch")
    out = {}
    with zipfile.ZipFile(p) as z:
        for name in sorted(z.namelist()):
            fid = name.rsplit("/", 1)[-1]
            if re.fullmatch(r"c[a-r]\d\d", fid):
                toks = (t.rsplit("/", 1)[0].upper() for t in z.read(name).decode("latin-1").split())
                out[fid] = [w for w in (re.sub("[^A-Z]", "", t) for t in toks) if w]
    return out


def files(role: str, words: Dict) -> List[str]:
    """Positives use files numbered ..0 to ..3; decoys use the rest."""
    return [f for f in sorted(words) if (f[-1] in "0123") == (role == "positive")]


RESPELL = [("^KN", "N"), ("^WR", "R"), ("^WH", "W"), ("PH", "F"), ("CK", "K"), ("QU", "KW"), ("X", "KS"), ("GH", ""),
           ("C(?=[EIY])", "S"), ("C(?!H)", "K")]


def abbreviate(word: str, strength: str, rng: np.random.Generator | None = None) -> str:
    """none | light | skeleton | strong. A leading vowel is always kept."""
    if strength == "none":
        return word
    if strength == "light":
        return word[0] + "".join(c for c in word[1:] if c not in "AEIOU" or rng.random() < 0.5)
    if strength == "strong":
        for a, b in RESPELL:
            word = re.sub(a, b, word)
        if not word:
            return ""
    w = re.sub(r"(.)\1", r"\1", word[0] + re.sub("[AEIOU]", "", word[1:]))
    return w[:4] if strength == "strong" else w


@functools.lru_cache(maxsize=4000)
def forms(path: str, sha: str, fid: str, strength: str) -> List[np.ndarray]:
    rng = np.random.default_rng([int(c) if c.isdigit() else ord(c) for c in fid])
    out = (abbreviate(w, strength, rng) for w in brown_words(path, sha)[fid])
    return [np.array([CODE[c] for c in w]) for w in out if w]


def fill(L: Layout, hold: np.ndarray, words: List[np.ndarray], genre: str, rng: np.random.Generator,
         entries: int | None = None) -> np.ndarray:
    """Fill the free positions run by run with whole words. The last word in a run is one that fits exactly if the
    source has one, otherwise a word cut to fit."""
    out = L.code.copy()
    if genre == "list":
        V = int(rng.integers(15, 81)) if entries is None else entries      # entries: Phase 5 amendment 1
        long = [i for i, w in enumerate(words) if len(w) >= 2]
        pick = [words[i] for i in rng.choice(long, size=V, replace=False)]
        p = 1 / np.arange(1, V + 1)
        stream = iter(pick[i] for i in rng.choice(V, size=2 * L.n, p=p / p.sum()))
        source = pick
    else:
        s = int(rng.integers(len(words)))
        stream = iter(words[s:] + words[:s] + words)
        source = words
    for a, b in L.run_slices(hold):
        while a < b:
            w = next(stream)
            if len(w) > b - a:
                fit = [x for x in source if len(x) == b - a]
                w = fit[int(rng.integers(len(fit)))] if fit else w[:b - a]
            out[a:a + len(w)] = w
            a += len(w)
    return out


def homophonic(x: np.ndarray, D: int, rng: np.random.Generator) -> np.ndarray:
    """Several symbols per letter, D symbols in all, extra symbols going to the most frequent letters."""
    u, inv, n = np.unique(x, return_inverse=True, return_counts=True)
    k = np.ones(len(u), dtype=np.int64)
    while k.sum() < D:
        k[np.argmax(n / k)] += 1
    base = np.r_[0, np.cumsum(k)[:-1]]
    return base[inv] + (rng.random(len(x)) * k[inv]).astype(np.int64)


def imitation(family: str, L: Layout, rng: np.random.Generator, plan: Dict, role: str, fid: str | None = None):
    """One C4 or C5 imitation note on layout L. Returns (codes, matched character set?)."""
    c, kind, genre = family.split("_")
    path, sha = plan["corpus"]["file"], plan["corpus"]["sha256"]
    digit = L.code >= 26
    hold = np.zeros(L.n, bool) if kind == "homophonic" else digit
    want, D = len(np.unique(L.code[~digit])), len(np.unique(L.code))
    tol, tries = plan["character_set_match"]["distinct_letters_within"], plan["character_set_match"]["max_tries"]
    pool = files(role, brown_words(path, sha))
    for _ in range(tries):
        f = fid or pool[int(rng.integers(len(pool)))]
        x = fill(L, hold, forms(path, sha, f, "none" if c == "C5" else kind), genre, rng)
        d = len(np.unique(x[~hold]))
        if abs(d - want) <= tol:
            return (homophonic(x, D, rng) if kind == "homophonic" else x), True
    return (homophonic(x, D, rng) if kind == "homophonic" else x), False


def make(family: str, L: Layout, rng: np.random.Generator, plan: Dict, role: str = "decoy", fid: str | None = None):
    if family in SHUFFLES:
        return shuffle(family, L.code, L.page, rng), True
    return imitation(family, L, rng, plan, role, fid)


def ensure_corpus(plan: Dict) -> str:
    """Present locally; on a GitHub runner it is downloaded from the recorded address. Hash-checked either way."""
    import urllib.request

    from .guard import on_ci

    p = ROOT / plan["corpus"]["file"]
    if not p.exists():
        if not on_ci():
            raise FileNotFoundError(f"{p}: see corpora/PROVENANCE_brown.md")
        p.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(plan["corpus"]["url"], timeout=120) as r:
            Path(p).write_bytes(r.read())
    if sha256_file(p) != plan["corpus"]["sha256"]:
        raise RuntimeError("Brown corpus hash mismatch")
    return plan["corpus"]["sha256"]
