"""Layouts and label-free structure measures for Phase 2 (configs/phase2/plan.yaml)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Sequence

import numpy as np

BASE = 64
MEASURES = ["R3", "R5", "H1", "H2", "H3", "LI", "LF", "GI", "GF", "BD", "PU", "PT"]
CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
CODE = {c: i for i, c in enumerate(CHARS)}


@dataclass
class Layout:
    page: np.ndarray        # 1 or 2, per character
    run: np.ndarray         # run index
    labels: dict            # LI, LF, GI, GF, BD, PU -> integer label per character
    starts: dict            # n -> start positions of n-character windows inside one run
    code: np.ndarray        # the reading itself

    @property
    def n(self) -> int:
        return len(self.page)

    def run_slices(self, hold: np.ndarray | None = None) -> List[tuple]:
        """(start, stop) of each run; if `hold` is given, runs are also cut at held positions, which are left out."""
        out, s = [], None
        for i in range(self.n + 1):
            brk = i == self.n or (i > 0 and self.run[i] != self.run[i - 1])
            if s is not None and (brk or (hold is not None and hold[i])):
                out.append((s, i))
                s = None
            if i < self.n and s is None and not (hold is not None and hold[i]):
                s = i
        return out


def layout(lines: Sequence[tuple]) -> Layout:
    """lines: (line id, text) with punctuation; '?' and any other mark breaks a run, '?' is dropped."""
    page, run, line, grp, code = [], [], [], [], []
    r = g = 0
    for li, (lid, text) in enumerate(lines):
        r += 1
        inside = False
        for ch in text:
            if ch in CODE:
                page.append(int(lid[1]))
                run.append(r)
                line.append(li)
                grp.append(g if inside else -1)
                code.append(CODE[ch])
                continue
            r += 1
            if ch == "(":
                inside, g = True, g + 1
            elif ch == ")":
                inside = False
    page, run, line, grp = map(np.array, (page, run, line, grp))
    n = len(page)
    first = lambda x: np.r_[True, x[1:] != x[:-1]]      # noqa: E731
    last = lambda x: np.r_[x[1:] != x[:-1], True]       # noqa: E731
    ends = np.cumsum(np.bincount(line, minlength=len(lines)))
    block = np.minimum((ends[line] - 1) * 8 // n, 7)    # whole lines, eight blocks of about equal length
    labels = {"LI": first(line), "LF": last(line), "GI": first(grp) & (grp >= 0), "GF": last(grp) & (grp >= 0),
              "BD": block, "PU": page - 1}
    starts = {k: np.flatnonzero(run[:n - k + 1] == run[k - 1:]) for k in (2, 3, 5)}
    return Layout(page, run, {k: v.astype(np.int64) for k, v in labels.items()}, starts, np.array(code))


def _entropy(counts: np.ndarray) -> np.ndarray:
    """Entropy in bits of each row of counts."""
    c = counts.astype(float)
    n = c.sum(1)
    return np.log2(n) - np.where(c > 0, c * np.log2(np.where(c > 0, c, 1)), 0).sum(1) / n


def _run_entropy(srt: np.ndarray) -> np.ndarray:
    """Entropy in bits of each row of sorted codes."""
    B, m = srt.shape
    new = np.ones((B, m), bool)
    new[:, 1:] = srt[:, 1:] != srt[:, :-1]
    at = np.flatnonzero(new.ravel())
    c = np.diff(np.r_[at, B * m]).astype(float)
    return np.log2(m) - np.bincount(at // m, c * np.log2(c), minlength=B) / m


def measure(X: np.ndarray, L: Layout) -> np.ndarray:
    """(B, n) character codes -> (B, len(MEASURES))."""
    X = np.atleast_2d(np.asarray(X, dtype=np.int64))
    B, n = X.shape
    rows = np.arange(B)[:, None]
    out = {}

    def grams(k):
        c = np.zeros((B, len(L.starts[k])), dtype=np.int64)
        for j in range(k):
            c = c * BASE + X[:, L.starts[k] + j]
        return c

    g2, g3, g5 = grams(2), grams(3), grams(5)
    s2, s3, s5 = (np.sort(g, axis=1) for g in (g2, g3, g5))
    out["R3"], out["R5"] = ((s[:, 1:] == s[:, :-1]).sum(1) / s.shape[1] for s in (s3, s5))

    def table(label, k):
        idx = (rows * k + label[None, :]) * BASE + X
        return np.bincount(idx.ravel(), minlength=B * k * BASE).reshape(B, k, BASE)

    h1 = _entropy(table(np.zeros(n, np.int64), 1)[:, 0])
    out["H1"] = h1
    out["H2"] = _run_entropy(s2) - _run_entropy(np.sort(g2 // BASE, axis=1))
    out["H3"] = _run_entropy(s3) - _run_entropy(np.sort(g3 // BASE, axis=1))
    for m, lab in L.labels.items():
        k = 8 if m == "BD" else 2
        t = table(lab, k)
        w = np.bincount(lab, minlength=k)
        out[m] = h1 - sum(w[j] / n * _entropy(t[:, j]) for j in range(k) if w[j])
    p2 = L.page[L.starts[3]] == 2
    out["PT"] = np.array([np.isin(a[p2], a[~p2]).mean() for a in g3])
    return np.stack([out[m] for m in MEASURES], axis=1)
