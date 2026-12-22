import itertools
import math

import numpy as np
import pytest

from mccormick import limits as M
from mccormick.families import abbreviate

TEXT = [["THE", "CAT", "SAT", "ON", "THE", "COT", "THE", "CUT", "CAT", "SET", "ON", "THE", "CAT"], ["A", "SEAT", "ON", "THE", "CAT"]]


def test_letter_model_is_a_distribution_and_finds_order():
    x = np.tile([0, 1, 2, 3], 400)
    m = M.LetterModel(x, 3, 4)
    assert m.bits(x) < 0.05
    r = np.random.default_rng(0).integers(0, 4, 40000)
    assert M.LetterModel(r[:20000], 3, 4).bits(r[20000:]) == pytest.approx(2, abs=0.02)
    m = M.LetterModel(r[:300], 2, 4)
    # all four continuations of each one-letter context sum to one
    for a in range(4):
        assert sum(2 ** -m.bits(np.array([a, b])) for b in range(4)) == pytest.approx(1)


def test_word_model_sums_to_one():
    m = M.WordModel(TEXT, extra=["ZEBRA"])
    ids = np.arange(m.V)
    assert m.p1.sum() == pytest.approx(1) and m.p1.min() > 0
    for a in range(m.V):
        assert m.p2(np.full(m.V, a), ids).sum() == pytest.approx(1)
    assert M.WordModel(TEXT, top=3).V == 3


def test_light_probabilities_sum_to_one_and_agree_with_the_rule():
    w = "SEATED"
    forms = {"S" + "".join(c for c, k in zip(w[1:], keep) if k)
             for keep in itertools.product([0, 1], repeat=5) if all(k or c in "AEIOU" for c, k in zip(w[1:], keep))}
    assert sum(M.light_probability(w, f) for f in forms) == pytest.approx(1)
    rng = np.random.default_rng(0)
    got = np.mean([abbreviate("SEAT", "light", rng) == "SAT" for _ in range(4000)])
    assert got == pytest.approx(M.light_probability("SEAT", "SAT"), abs=0.03)
    assert M.light_probability("SEAT", "SIT") == 0


@pytest.mark.parametrize("strength,forms", [("skeleton", ["TH", "CT", "ST", "ON"]), ("light", ["TH", "CT", "SAT", "ON"])])
@pytest.mark.parametrize("context", [True, False])
def test_posterior_matches_brute_force(strength, forms, context):
    m = M.WordModel(TEXT)
    c = [M.Candidates(m, strength).get(f) for f in forms]
    p = {}
    for combo in itertools.product(*[range(len(x[0])) for x in c]):
        ids = [int(c[t][0][j]) for t, j in enumerate(combo)]
        v = np.prod([c[t][1][j] for t, j in enumerate(combo)]) * m.p1[ids[0]]
        for a, b in zip(ids, ids[1:]):
            v *= m.p2(np.array(a), np.array(b)) if context else m.p1[b]
        p[tuple(ids)] = float(v)
    q = np.array(list(p.values())) / sum(p.values())
    out = M.posterior(m, c, context)
    assert len(q) > 2 and out["bits"] == pytest.approx(-(q * np.log2(q)).sum())
    for t in range(len(forms)):
        marg = {}
        for k, v in p.items():
            marg[k[t]] = marg.get(k[t], 0) + v
        assert out["best"][t] == max(marg, key=marg.get)


def test_lengths_and_verdicts():
    assert M.log2_factorial(26) == pytest.approx(math.log2(math.factorial(26)))
    assert [M.by_length(100, x) for x in (50, 80, 200, None)] == M.WORST
    assert M.codebook_needed(np.minimum(np.arange(1, 1001), 50), 1024, 5.0) == 100
    assert M.codebook_needed(np.arange(1, 1001), 1024, 5.0) is None
    assert M.worst(["BORDERLINE", "ENOUGH_IN_PRINCIPLE"]) == "BORDERLINE"
