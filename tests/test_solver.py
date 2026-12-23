"""Phase 4 solver, on small made-up cases."""
import itertools

import numpy as np
import pytest

from mccormick import cipher as K, solver as S, synthetic
from mccormick.runmeta import ROOT, load_config

CFG = load_config(ROOT / "configs/phase4/solver.yaml")


@pytest.fixture(scope="module")
def lm():
    rng = np.random.default_rng(1)
    clean = lambda t: "".join(c for c in t if "A" <= c <= "Z")      # noqa: E731
    return S.IntLM([clean("".join(synthetic.lines(rng, 4000)))], 3), clean("".join(synthetic.lines(rng, 40)))[:500]


def test_score_matches_slow_count(lm):
    m, text = lm
    x = np.array([ord(c) - 65 for c in text[:60]])
    runs = np.repeat([0, 1, 2], [7, 23, 30])
    slow = 0
    for r in range(3):
        y = x[runs == r]
        for i in range(len(y)):
            g = y[max(0, i - 2):i + 1]
            slow += int(m.table[m.off[len(g) - 1] + int(sum(int(c) * 26 ** (len(g) - 1 - j) for j, c in enumerate(g)))])
    assert m.score(x, runs) == slow


@pytest.mark.parametrize("w,b", [(3, 0), (3, 1), (5, 0), (5, 1)])
def test_column_map_is_a_rearrangement_and_matches_by_hand(w, b):
    perm = np.random.default_rng(w).permutation(w)
    m = S.column_map([17, 11], perm, b)
    assert sorted(m[:17]) == list(range(17)) and sorted(m[17:]) == list(range(17, 28))
    cells = [(r, c) for r in range(6) for c in range(w) if r * w + c < 17]
    order = sorted(cells, key=lambda rc: (list(perm).index(rc[1]), rc[0]) if b else (rc[0], list(perm).index(rc[1])))
    want = {r * w + c: k for k, (r, c) in enumerate(order)}
    assert [want[i] for i in range(17)] == m[:17].tolist()


@pytest.mark.parametrize("kind", K.KINDS)
def test_solver_reaches_truth_and_repeats(lm, kind):
    m, text = lm
    rng = np.random.default_rng(5)
    pt = np.array([ord(c) - 65 for c in text])
    page, runs = np.repeat([1, 2], 250), np.repeat(np.arange(10), 50)
    cfg = {"one_to_one": {**CFG["solver"]["one_to_one"], "chains": 6}, "homophonic": {**CFG["solver"]["homophonic"], "chains": 6},
           "columns": {**CFG["solver"]["columns"], "widths": [2, 6], "keep": 2}}
    y = rng.permutation(26)[pt]
    pr = runs
    if kind == "columns":
        z = np.empty_like(y)
        z[S.column_map([250, 250], rng.permutation(5), 1)] = y
        y, pr = z, page
    if kind == "homophonic":
        y = y + 26 * (rng.random(500) < 0.2) * (y < 4)
    a = S.solve(kind, y, runs, page, m, np.random.default_rng(3), cfg)
    b = S.solve(kind, y, runs, page, m, np.random.default_rng(3), cfg)
    assert a["score"] == b["score"] and (a["plain"] == b["plain"]).all()
    assert a["score"] >= m.score(pt, pr)
    assert a["score"] == m.score(a["plain"], pr)


def test_file_roles_do_not_overlap():
    digits = list(itertools.chain(*CFG["file_roles"].values()))
    assert sorted(digits) == list(range(10))
