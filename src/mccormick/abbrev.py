"""EXPLORATORY abbreviated-English test (Phase 6): do the groups fit abbreviated English words better than shuffles do?

Statistics only. Words are used once, to build a table of how likely each written form is; the table keeps no words, so
nothing here can name a candidate word or say which groups fit."""
from __future__ import annotations

import ctypes as C
import functools
import json
import os
import subprocess
from collections import Counter
from dataclasses import dataclass
from typing import Dict, List, Sequence, Tuple

import numpy as np

from . import cipher as K, families as F, phase2 as P
from .intervals import clopper_pearson
from .runmeta import ROOT, load_config, sha256_file
from .structure import CODE, Layout

PLAN6 = ROOT / "configs/phase6/plan.yaml"
SRC = ROOT / "src/mccormick/shuffle.c"
STRENGTHS = ["light", "skeleton", "strong"]
NULLS = ["C2", "C3", "C3r"]
GENRES = ["running", "list"]


# ---------------------------------------------------------------- groups

@dataclass
class Groups:
    x: np.ndarray          # letters 0..25
    page: np.ndarray
    at: np.ndarray         # start of each group
    len: np.ndarray

    @property
    def copy(self) -> np.ndarray:
        """Position map that rewrites every repeated group from its first occurrence."""
        m, seen = np.arange(len(self.x)), {}
        for a, n in zip(self.at.tolist(), self.len.tolist()):
            b = seen.setdefault(self.x[a:a + n].tobytes(), a)
            m[a:a + n] = np.arange(b, b + n)
        return m

    def with_letters(self, x: np.ndarray) -> "Groups":
        return Groups(x, self.page, self.at, self.len)


def groups(lines: Sequence[Tuple[str, str]]) -> Groups:
    """lines: (line id, text with visible gaps). A group is an unbroken stretch of letters between gaps, marks and digits."""
    x, page, at, n = [], [], [], []
    for lid, text in lines:
        inside = False
        for ch in text:
            if ch in CODE and CODE[ch] < 26:
                if not inside:
                    at.append(len(x))
                    n.append(0)
                n[-1] += 1
                x.append(CODE[ch])
                page.append(int(lid[1]))
                inside = True
            else:
                inside = False
    return Groups(np.array(x), np.array(page), np.array(at), np.array(n))


def spaced_readings(plan2: Dict) -> List[List[Tuple[str, str]]]:
    """The 104 readings of Phase 2, in the same order and with the same draws, with each variant's visible gaps."""
    out = []
    docs = {v: json.loads((ROOT / f"transcriptions/{v}.json").read_text())["lines"] for v in plan2["readings"]["frozen"]}
    plain = P.readings(plan2)                                       # checks the frozen hashes
    for i, (name, lines) in enumerate(plain):
        if name in docs:
            got = [(d["line"], d["text"]) for d in docs[name]]
        else:
            rng = np.random.default_rng([plan2["seed"], 1, i - len(docs)])
            got = [(d["line"], "".join((" " if c["gap_before"] else "") + c["options"][int(rng.integers(len(c["options"])))]
                                       for c in d["cells"])) for d in docs["reconciled"]]
        if [(a, t.replace(" ", "")) for a, t in got] != [tuple(v) for v in lines]:
            raise RuntimeError(f"{name}: gaps do not line up with the Phase 2 reading")
        out.append(got)
    return out


# ---------------------------------------------------------------- shuffles

@functools.lru_cache(maxsize=1)
def _lib():
    out = ROOT / "build" / f"shuffle_{sha256_file(SRC)[:16]}.so"
    if not out.exists():
        out.parent.mkdir(exist_ok=True)
        tmp = out.with_suffix(f".{os.getpid()}.tmp")
        subprocess.run(["cc", "-O2", "-shared", "-fPIC", "-o", str(tmp), str(SRC)], check=True)
        os.replace(tmp, out)
    d = C.CDLL(str(out))
    d.shuffles.argtypes = [C.c_void_p, C.c_void_p, C.c_int, C.c_int, C.c_int, C.c_uint64, C.c_void_p]
    d.shuffles.restype = None
    return d


def shuffles(g: Groups, keep_pairs: bool, reps: int, seed: int) -> np.ndarray:
    """(reps, letters): shuffled within each page, the groups' positions and lengths held."""
    x = g.x.astype(np.uint8)
    plen = np.array([int((g.page == p).sum()) for p in np.unique(g.page)], dtype=np.int32)
    out = np.empty((reps, len(x)), dtype=np.uint8)
    _lib().shuffles(x.ctypes.data, plen.ctypes.data, len(plen), int(keep_pairs), reps, seed, out.ctypes.data)
    return out


# ---------------------------------------------------------------- how likely a group is, as abbreviated words

def written_forms(word: str, strength: str) -> Dict[str, float]:
    """Every form the Phase 2 rule can give a word, with its probability."""
    if strength != "light":
        w = F.abbreviate(word, strength)
        return {w: 1.0} if w else {}
    out = {word[0]: 1.0}
    for ch in word[1:]:
        new: Dict[str, float] = {}
        for f, p in out.items():
            if ch in "AEIOU":
                new[f] = new.get(f, 0) + p / 2
                new[f + ch] = new.get(f + ch, 0) + p / 2
            else:
                new[f + ch] = new.get(f + ch, 0) + p
        out = new
    return out


class Table:
    """Probability of each written form (single-word frequencies x the abbreviation rule), and how many bits it leaves
    open about the word behind it. Holds numbers only."""

    def __init__(self, texts: Sequence[Sequence[str]], strength: str, cfg: Dict):
        self.max, self.w, self.j = cfg["longest_form"], cfg["word_weight"], cfg["join"]
        n = Counter(w for t in texts for w in t)
        total = sum(n.values())
        p, plogp = Counter(), Counter()
        for w, c in n.items():
            for f, q in written_forms(w, strength).items():
                if len(f) <= self.max:
                    v = c / total * q
                    p[f] += v
                    plogp[f] += v * np.log2(v)
        letters = np.zeros(26)
        for f, v in p.items():
            for ch in f:
                letters[CODE[ch]] += v
        self.letter = np.log2((letters + 1e-6) / (letters + 1e-6).sum())
        self.keys, self.p, self.h = {}, {}, {}
        for k in range(1, self.max + 1):
            fs = [f for f in p if len(f) == k]
            code = np.array([self._code([CODE[c] for c in f]) for f in fs] or [-1], dtype=np.int64)
            o = np.argsort(code)
            v = np.array([p[f] for f in fs] or [0.0])
            self.keys[k], self.p[k] = code[o], v[o]
            self.h[k] = np.array([np.log2(p[f]) - plogp[f] / p[f] for f in fs] or [0.0])[o]      # entropy of the word given the form
        self.by_len = np.array([0.0] + [self.p[k].sum() for k in range(1, self.max + 1)])

    @staticmethod
    def _code(v) -> int:
        c = 0
        for a in v:
            c = c * 26 + int(a)
        return c

    def _look(self, k: int, q: np.ndarray, which: Dict) -> np.ndarray:
        i = np.minimum(np.searchsorted(self.keys[k], q), len(self.keys[k]) - 1)
        return np.where(self.keys[k][i] == q, which[k][i], 0.0)

    @functools.lru_cache(maxsize=None)
    def length_total(self, n: int) -> float:
        """Total weight of all ways to fill n letters with whole forms, so that groups are compared within their length."""
        a = [1.0]
        for e in range(1, n + 1):
            a.append(sum(a[e - k] * self.j * self.by_len[k] for k in range(1, min(e, self.max) + 1)))
        return a[n]

    def score(self, X: np.ndarray, g: Groups) -> np.ndarray:
        """Bits per letter for each row of X, higher = more like abbreviated English. A group is one word, or several run
        together; the letter model takes groups no word fits."""
        X = X.astype(np.int64)
        total = np.zeros(len(X))
        for n in np.unique(g.len):
            idx = g.at[g.len == n][:, None] + np.arange(n)
            B = X[:, idx]                                            # rows x groups x n
            a = [np.ones(B.shape[:2])] + [np.zeros(B.shape[:2]) for _ in range(n)]
            code = [np.zeros(B.shape[:2], dtype=np.int64) for _ in range(n)]
            for e in range(1, n + 1):
                for s in range(max(0, e - self.max), e):
                    code[s] = code[s] * 26 + B[:, :, e - 1]
                    a[e] += a[s] * self.j * self._look(e - s, code[s], self.p)
            z = self.length_total(int(n))
            words = a[n] / z if z > 0 else np.zeros(B.shape[:2])
            total += np.log2(self.w * words + (1 - self.w) * np.exp2(self.letter[B].sum(2))).sum(1)
        return total / g.len.sum()

    def ambiguity(self, g: Groups) -> Dict:
        """Share of groups that fit at least one single word, and mean bits left open per such group."""
        fit, bits = 0, 0.0
        for a, n in zip(g.at, g.len):
            if n > self.max:
                continue
            q = np.array([self._code(g.x[a:a + n])])
            if self._look(int(n), q, self.p)[0] > 0:
                fit += 1
                bits += float(self._look(int(n), q, self.h)[0])
        return {"groups": len(g.at), "fit_one_word": fit, "share_fit": fit / len(g.at), "bits_per_fitting_group": bits / max(fit, 1)}


# ---------------------------------------------------------------- setup, known answers, test

@functools.lru_cache(maxsize=1)
def setup():
    """(phase 6 plan, phase 2 plan, words by file, solver file roles, groups of each of the 104 readings)."""
    plan2 = P.load_plan()
    F.ensure_corpus(plan2)
    words = F.brown_words(plan2["corpus"]["file"], plan2["corpus"]["sha256"])
    roles = load_config(ROOT / "configs/phase4/solver.yaml")
    return load_config(PLAN6), plan2, words, roles, [groups(r) for r in spaced_readings(plan2)]


@functools.lru_cache(maxsize=3)
def table(strength: str) -> Table:
    cfg, _, words, roles, _ = setup()
    return Table([words[f] for f in K.pool("model", words, roles)], strength, cfg["model"])


def known_answer(strength: str, genre: str, fid: str, misread: float, rng) -> Groups:
    """Held-out English, abbreviated, written into the groups of a randomly drawn reading. Lists are drawn until they
    repeat themselves as much as the notes do (the Phase 5 amendment 1 target)."""
    _, plan2, _, _, lay = setup()
    a = load_config(ROOT / "configs/phase5/plan.yaml")["amendment_1"]
    g = lay[int(rng.integers(len(lay)))]
    n = len(g.x)
    run = np.repeat(np.arange(len(g.at)), g.len)
    starts = {k: np.flatnonzero(run[:n - k + 1] == run[k - 1:]) for k in (2, 3, 5)}
    L = Layout(g.page, run, {}, starts, g.x)
    forms = F.forms(plan2["corpus"]["file"], plan2["corpus"]["sha256"], fid, strength)
    if genre == "running":
        x = F.fill(L, np.zeros(n, bool), forms, "running", rng)
    else:
        (lo, hi), (v0, v1) = a["repeat_share_3"], a["different_words"]
        best = None
        for _ in range(a["max_draws"]):
            most = min(v1, sum(len(w) >= 2 for w in forms))
            y = F.fill(L, np.zeros(n, bool), forms, "list", rng, int(np.exp(rng.uniform(np.log(v0), np.log(most + 1)))))
            r = K.repeat_share(y, L)
            miss = max(lo - r, r - hi, 0)
            if best is None or miss < best[0]:
                best = (miss, y)
            if miss == 0:
                break
        if best[0] > 0:
            raise RuntimeError(f"{fid} {strength}: no list met the repetition target")
        x = best[1]
    return g.with_letters(K.misread(x, misread, rng) if misread else x)


def null_scores(g: Groups, t: Table, null: str, reps: int, seed: int) -> np.ndarray:
    X = shuffles(g, null != "C2", reps, seed)
    return t.score(X[:, g.copy] if null == "C3r" else X, g)


def test(g: Groups, t: Table, reps: int, batch: int, seed: Sequence[int], stop_after: int | None = None) -> Dict:
    """p-value against each kind of shuffle of the same text. stop_after: give up on a text once that many shuffles have
    matched it in any kind, because it can no longer reach the level (used for known answers, where only that matters)."""
    s = float(t.score(g.x[None], g)[0])
    out = {"score": s, "p": {}, "excess": {}}
    for i, null in enumerate(NULLS):
        hit = done = 0
        tot = 0.0
        while done < reps:
            b = min(batch, reps - done)
            sd = int(np.random.SeedSequence([*seed, i, done]).generate_state(1, np.uint64)[0])
            v = null_scores(g, t, null, b, sd)
            hit, done, tot = hit + int((v >= s).sum()), done + b, tot + float(v.sum())
            if stop_after is not None and hit >= stop_after:
                break
        out["p"][null] = (1 + hit) / (1 + done)
        out["excess"][null] = s - tot / done
        if stop_after is not None and hit >= stop_after:
            break
    out["complete"] = len(out["p"]) == len(NULLS) and (stop_after is None or hit < stop_after)
    return out


def share(k: int, n: int) -> Dict:
    return {"n": n, "successes": k, "share": k / n, "ci95": list(clopper_pearson(k, n, 0.95))}


# ---------------------------------------------------------------- gate units, lock, public filter

LOCK6 = ROOT / "configs/phase6/LOCK.json"
PUBLIC_KEYS = {"kinds", "light", "skeleton", "strong", "outcome", "readings", "readings_passing", "level", "p_min", "p_max",
               "C2", "C3", "C3r", "share_fit_min", "share_fit_max", "share_fit_shuffles", "bits_per_fitting_group_min",
               "bits_per_fitting_group_max"}
PUBLIC_WORDS = ("NOT_DETECTED", "UNTESTABLE_AT_THIS_LENGTH")


def check_locks() -> None:
    """The Phase 5 lock must still hold unchanged, and Phase 6 must have its own committed lock."""
    from .prereg import NotPermitted, check_lock
    check_lock()
    rel = str(LOCK6.relative_to(ROOT))
    if not LOCK6.exists() or subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=ROOT, capture_output=True).returncode \
            or subprocess.run(["git", "diff", "--quiet", "HEAD", "--", rel], cwd=ROOT).returncode:
        raise NotPermitted("amendment 2 is not approved and locked")
    check_lock(json.loads(LOCK6.read_text()))


def public(x):
    """Numbers and the fixed outcome words only."""
    from .prereg import NotPermitted
    if isinstance(x, (bool, int, float)) or (isinstance(x, str) and x in PUBLIC_WORDS):
        return x
    if isinstance(x, dict) and set(x) <= PUBLIC_KEYS:
        return {k: public(v) for k, v in x.items()}
    raise NotPermitted("only numbers and fixed outcome words may be made public")


def exchange(x: np.ndarray, kind: str, rng) -> np.ndarray:
    """The same text with its letters exchanged for others: structure kept, English gone."""
    if kind == "relabel":
        return rng.permutation(26)[x]
    o, m = np.argsort(-np.bincount(x, minlength=26), kind="stable"), np.arange(26)
    for i in range(0, 24, 3):
        m[o[i:i + 3]] = np.roll(o[i:i + 3], 1 + int(rng.integers(2)))
    m[o[24:]] = o[24:][::-1]
    return m[x]


def gaps_ignored(strength: str, fid: str, misread: float, rng) -> Groups:
    """Words written one after another through each page, wherever the notes' visible gaps fall."""
    _, plan2, _, _, lay = setup()
    g = lay[int(rng.integers(len(lay)))]
    L = Layout(g.page, g.page, {}, {}, g.x)
    forms = F.forms(plan2["corpus"]["file"], plan2["corpus"]["sha256"], fid, strength)
    return g.with_letters(K.misread(F.fill(L, np.zeros(len(g.x), bool), forms, "running", rng), misread, rng))


def gate_unit(strength: str, kind: str, genre: str, i: int, files: Sequence[str], seed: int) -> Dict:
    """kind: power | gaps_ignored | relabel | near. The text of one (genre, file) is the same for power and false alarms."""
    cfg = setup()[0]
    c, q = cfg["test"], cfg["gate"]
    ids = [seed, STRENGTHS.index(strength), GENRES.index(genre), i]
    t = table(strength)
    if kind == "gaps_ignored":
        g = gaps_ignored(strength, files[i], q["misread"], np.random.default_rng([*ids, 1]))
    else:
        g = known_answer(strength, genre, files[i], q["misread"], np.random.default_rng([*ids, 0]))
    if kind in ("power", "gaps_ignored"):
        r = test(g, t, c["shuffles"], c["batch"], [*ids, 2, kind == "power"], stop_after=1)
        return {"passes": r["complete"]}
    k = list(q["false_alarm_kinds"]).index(kind)
    g = g.with_letters(exchange(g.x, kind, np.random.default_rng([*ids, 3, k])))
    return {"p": max(test(g, t, q["false_alarm_shuffles"], c["batch"], [*ids, 4, k])["p"].values())}


def ambiguity_numbers(t: Table, g: Groups) -> Dict:
    a = t.ambiguity(g)
    return {"share_fit": a["share_fit"], "bits_per_fitting_group": a["bits_per_fitting_group"]}


def summary(rows: Sequence[Dict], lev: float) -> Dict:
    """Numbers for one strength over all readings. outcome is None when a reading passes; the caller then holds everything."""
    n = sum(all(p < lev for p in r["p"].values()) for r in rows)
    out = {"outcome": None if n else "NOT_DETECTED", "readings": len(rows), "readings_passing": n,
           "p_min": {k: min(r["p"][k] for r in rows) for k in NULLS}, "p_max": {k: max(r["p"][k] for r in rows) for k in NULLS},
           "share_fit_shuffles": float(np.mean([r["share_fit_shuffles"] for r in rows]))}
    for k in ("share_fit", "bits_per_fitting_group"):
        out |= {f"{k}_min": min(r[k] for r in rows), f"{k}_max": max(r[k] for r in rows)}
    return out
