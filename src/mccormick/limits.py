"""Phase 3: how much text each kind of system needs for a unique reading (configs/phase3/plan.yaml)."""
from __future__ import annotations

import math
import re
from functools import lru_cache
from typing import Dict, List, Sequence

import numpy as np

from .families import abbreviate


class LetterModel:
    """Witten-Bell letter model on codes 0..25, stored as sorted n-gram tables."""

    def __init__(self, x: np.ndarray, order: int, size: int = 26):
        self.order, self.size = order, size
        self.grams, self.ctx = [], []
        for k in range(1, order + 1):
            g, c = np.unique(self._codes(x, k), return_counts=True)
            h, first = np.unique(g // size, return_index=True)
            self.grams.append((g, c))
            self.ctx.append((h, np.add.reduceat(c, first), np.diff(np.r_[first, len(g)])))

    def _codes(self, x, k):
        c = np.zeros(len(x) - k + 1, dtype=np.int64)
        for j in range(k):
            c = c * self.size + x[j:len(x) - k + 1 + j]
        return c

    @staticmethod
    def _get(keys, vals, q):
        i = np.minimum(np.searchsorted(keys, q), len(keys) - 1)
        return np.where(keys[i] == q, vals[i], 0)

    def bits(self, x: np.ndarray) -> float:
        """Mean bits per letter over letters that have a full context."""
        n = self.order
        p = np.full(len(x) - n + 1, 1 / self.size)
        for k in range(1, n + 1):
            g = self._codes(x, k)[n - k:]
            (gk, gc), (hk, hc, ht) = self.grams[k - 1], self.ctx[k - 1]
            c, N, T = self._get(gk, gc, g), self._get(hk, hc, g // self.size), self._get(hk, ht, g // self.size)
            seen = N > 0
            p = np.where(seen, (c + T * p) / np.where(seen, N + T, 1), p)
        return float(-np.log2(p).mean())


class WordModel:
    """Witten-Bell one- and two-word model over a closed vocabulary."""

    def __init__(self, texts: Sequence[Sequence[str]], extra: Sequence[str] = (), top: int | None = None):
        words, counts = np.unique(np.array([w for t in texts for w in t]), return_counts=True)
        if top is not None:
            keep = np.sort(np.lexsort((words, -counts))[:top])
            words, counts = words[keep], counts[keep]
        have = set(words.tolist())
        self.words = words.tolist() + sorted(set(extra) - have)
        self.id = {w: i for i, w in enumerate(self.words)}
        self.V = len(self.words)
        c = np.r_[counts, np.zeros(self.V - len(words), dtype=np.int64)].astype(float)
        self.p1 = (c + len(words) / self.V) / (c.sum() + len(words))
        pairs = []
        for t in texts:
            ids = np.array([self.id.get(w, -1) for w in t], dtype=np.int64)
            ok = (ids[:-1] >= 0) & (ids[1:] >= 0)
            pairs.append(ids[:-1][ok] * self.V + ids[1:][ok])
        self.pk, self.pc = np.unique(np.concatenate(pairs), return_counts=True)
        prev = self.pk // self.V
        self.n = np.bincount(prev, self.pc, minlength=self.V)
        self.t = np.bincount(prev, minlength=self.V).astype(float)

    def p2(self, prev: np.ndarray, cur: np.ndarray) -> np.ndarray:
        """p(cur | prev), broadcasting."""
        q = np.asarray(prev) * self.V + np.asarray(cur)
        i = np.minimum(np.searchsorted(self.pk, q), len(self.pk) - 1)
        c = np.where(self.pk[i] == q, self.pc[i], 0)
        N, T, base = self.n[prev], self.t[prev], self.p1[cur]
        return np.where(N > 0, (c + T * base) / np.where(N > 0, N + T, 1), base)

    def bits(self, text: Sequence[str], context: bool) -> float:
        ids = np.array([self.id[w] for w in text if w in self.id])
        return float(-np.log2(self.p2(ids[:-1], ids[1:]) if context else self.p1[ids]).mean())


# ---------------------------------------------------------------- abbreviation

def consonant_key(word: str) -> str:
    return word[0] + re.sub("[AEIOU]", "", word[1:])


@lru_cache(maxsize=None)
def light_probability(word: str, form: str) -> float:
    """Probability that the light rule turns word into form."""
    if word[0] != form[0]:
        return 0.0
    ways = [1.0] + [0.0] * (len(form) - 1)          # ways[j]: probability that form[:j+1] is written so far
    for ch in word[1:]:
        vowel = ch in "AEIOU"
        new = [w * 0.5 if vowel else 0.0 for w in ways]
        for j in range(1, len(form)):
            if form[j] == ch:
                new[j] += ways[j - 1] * (0.5 if vowel else 1.0)
        ways = new
    return ways[-1]


class Candidates:
    """Which vocabulary words can produce a written form, and with what probability."""

    def __init__(self, model: WordModel, strength: str):
        self.strength, self.model, self.index = strength, model, {}
        for i, w in enumerate(model.words):
            k = consonant_key(w) if strength == "light" else abbreviate(w, strength)
            if k:
                self.index.setdefault(k, []).append(i)

    def get(self, form: str):
        if self.strength != "light":
            ids = np.array(self.index[form])
            return ids, np.ones(len(ids))
        ids = self.index[consonant_key(form)]
        e = np.array([light_probability(self.model.words[i], form) for i in ids])
        return np.array(ids)[e > 0], e[e > 0]


def posterior(model: WordModel, cands: List[tuple], context: bool) -> Dict:
    """Exact entropy over all readings (bits), and the most probable word at each place."""
    if not context:
        H, best = 0.0, []
        for ids, e in cands:
            p = model.p1[ids] * e
            p = p / p.sum()
            H += float(-(p[p > 0] * np.log2(p[p > 0])).sum())
            best.append(int(ids[np.argmax(p)]))
        return {"bits": H, "best": best}
    n = len(cands)
    steps = [model.p2(cands[t - 1][0][:, None], cands[t][0][None, :]) * cands[t][1][None, :] for t in range(1, n)]
    beta = [None] * n
    beta[-1] = np.ones(len(cands[-1][0]))
    for t in range(n - 2, -1, -1):
        b = steps[t] @ beta[t + 1]
        beta[t] = b / b.max()
    mu = model.p1[cands[0][0]] * cands[0][1] * beta[0]
    mu = mu / mu.sum()
    ent = lambda q: -np.where(q > 0, q * np.log2(np.where(q > 0, q, 1)), 0).sum(-1)      # noqa: E731
    H, best = float(ent(mu)), [int(cands[0][0][np.argmax(mu)])]
    for t in range(1, n):
        q = steps[t - 1] * beta[t][None, :]
        q = q / q.sum(1, keepdims=True)
        H += float((mu * ent(q)).sum())
        mu = mu @ q
        best.append(int(cands[t][0][np.argmax(mu)]))
    return {"bits": H, "best": best}


# ---------------------------------------------------------------- lengths and verdicts

def log2_factorial(n: int) -> float:
    return math.lgamma(n + 1) / math.log(2)


def by_length(usable: float, needed: float | None) -> str:
    """needed None = no finite length is enough."""
    if needed is None:
        return "NO_LENGTH_IS_ENOUGH"
    r = usable / needed
    return "ENOUGH_IN_PRINCIPLE" if r >= 2 else "BORDERLINE" if r >= 1 else "NOT_ENOUGH"


def codebook_needed(types: np.ndarray, V: int, h: float) -> int | None:
    """Smallest n from which groups x redundancy covers distinct groups x log2(V); types[n-1] = distinct in first n."""
    n = np.arange(1, len(types) + 1)
    short = np.flatnonzero(n * (math.log2(V) - h) < types * math.log2(V))
    if len(short) == 0:
        return 1
    return None if short[-1] == len(types) - 1 else int(short[-1] + 2)


def bootstrap(values: Sequence[float], rng: np.random.Generator, reps: int = 2000) -> Dict:
    v = np.asarray(values, float)
    m = v[rng.integers(len(v), size=(reps, len(v)))].mean(1)
    return {"mean": float(v.mean()), "ci95": np.quantile(m, [0.025, 0.975]).tolist(), "n": len(v)}


WORST = ["ENOUGH_IN_PRINCIPLE", "BORDERLINE", "NOT_ENOUGH", "NO_LENGTH_IS_ENOUGH"]


def worst(v: Sequence[str]) -> str:
    return max(v, key=WORST.index)
