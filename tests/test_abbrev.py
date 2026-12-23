"""Phase 6 exploratory test: the shuffles, the word-form table and the test itself, on made-up text only."""
import itertools
from collections import Counter

import numpy as np
import pytest

from mccormick import abbrev as B

CFG = {"longest_form": 12, "word_weight": 0.5, "join": 0.3}
TEXTS = [["THE", "BOAT", "WENT", "TO", "THE", "HARBOR", "AND", "THE", "BAT", "SAT"]]


def pages(x, plen):
    return np.split(x, np.cumsum(plen)[:-1])


def toy(lens, x, page=None):
    lens = np.array(lens)
    return B.Groups(np.array(x), np.ones(len(x), int) if page is None else np.array(page), np.r_[0, np.cumsum(lens)[:-1]], lens)


def test_groups_split_at_gaps_marks_and_digits():
    g = B.groups([("P1L01", "AB C(DE)"), ("P2L01", "F1GH-I")])
    assert g.len.tolist() == [2, 1, 2, 1, 2, 1] and g.page.tolist() == [1] * 5 + [2] * 4
    assert g.x.tolist() == list(range(9))


def test_shuffles_keep_what_they_should():
    rng = np.random.default_rng(1)
    x = rng.integers(0, 6, 120)
    g = toy([4] * 30, x, [1] * 50 + [2] * 70)
    for keep in (False, True):
        X = B.shuffles(g, keep, 50, 7)
        assert len({r.tobytes() for r in X}) == 50
        for r in X:
            for a, b in zip(pages(x, [50, 70]), pages(r.astype(int), [50, 70])):
                assert Counter(a.tolist()) == Counter(b.tolist())
                if keep:
                    assert a[0] == b[0] and a[-1] == b[-1]
                    assert Counter(zip(a.tolist(), a[1:].tolist())) == Counter(zip(b.tolist(), b[1:].tolist()))


def test_pair_shuffle_is_uniform():
    x = [0, 1, 0, 2, 0, 1, 1, 0, 2, 2, 0]
    pairs = lambda v: Counter(zip(v, v[1:]))      # noqa: E731
    every = {(0, *m, 0) for m in set(itertools.permutations(x[1:-1])) if pairs((0, *m, 0)) == pairs(x)}
    n = Counter(tuple(r) for r in B.shuffles(toy([len(x)], x), True, 40000, 3).tolist())
    assert set(n) == every
    e = 40000 / len(every)
    chi2 = sum((n[k] - e) ** 2 / e for k in every)
    assert chi2 < len(every) - 1 + 5 * np.sqrt(2 * (len(every) - 1))


def test_repeated_groups_stay_repeated():
    g = toy([3, 2, 3, 2], [1, 2, 3, 4, 5, 1, 2, 3, 6, 7])
    X = B.shuffles(g, True, 20, 1)[:, g.copy]
    assert (X[:, 0:3] == X[:, 5:8]).all()


@pytest.mark.parametrize("strength", B.STRENGTHS)
def test_forms_are_a_distribution_and_match_the_rule(strength):
    f = B.written_forms("HARBOR", strength)
    assert sum(f.values()) == pytest.approx(1)
    rng = np.random.default_rng(0)
    assert {B.F.abbreviate("HARBOR", strength, rng) for _ in range(300)} == set(f)


def test_group_probabilities_sum_to_one_within_a_length():
    t = B.Table(TEXTS, "skeleton", CFG)
    for n in (1, 2, 3):
        X = np.array(list(itertools.product(range(26), repeat=n)))
        g = toy([n], X[0])
        assert np.exp2(t.score(X, g) * n).sum() == pytest.approx(1, abs=1e-6)


def test_ambiguity_counts_words_behind_a_form():
    t = B.Table(TEXTS, "skeleton", CFG)                    # BOAT and BAT both give BT, equally often
    a = t.ambiguity(toy([2, 3], [1, 19, 25, 25, 25]))
    assert a["fit_one_word"] == 1 and a["bits_per_fitting_group"] == pytest.approx(1)


def test_table_keeps_no_words():
    t = B.Table(TEXTS, "light", CFG)
    held = [v for d in (t.keys, t.p, t.h) for v in d.values()] + [t.letter, t.by_len]
    assert all(isinstance(v, np.ndarray) and v.dtype.kind in "if" for v in held)
    assert not any(isinstance(v, (str, list)) for v in vars(t).values())


def test_exchange_keeps_structure_and_changes_letters():
    rng = np.random.default_rng(2)
    x = rng.integers(0, 26, 400)
    for kind in ("relabel", "near"):
        y = B.exchange(x, kind, rng)
        assert len(set(zip(x.tolist(), y.tolist()))) == len(set(x.tolist())) == len(set(y.tolist()))
    assert (y != x).all()


def row(p):
    return {"p": dict.fromkeys(B.NULLS, p), "share_fit": .5, "bits_per_fitting_group": 3.0, "share_fit_shuffles": .5}


def test_outcomes_and_public_filter():
    from mccormick.prereg import NotPermitted
    quiet = B.summary([row(.2), row(.9)], 1e-4)
    assert B.public({"kinds": {"light": quiet}, "level": 1e-4})["kinds"]["light"]["outcome"] == "NOT_DETECTED"
    loud = B.summary([row(.2), row(1e-5)], 1e-4)            # one reading is enough to hold everything back
    assert loud["readings_passing"] == 1
    for bad in (loud, {"outcome": "HELLO"}, {"word": 1}):
        with pytest.raises(NotPermitted):
            B.public(bad)


def test_nothing_runs_before_the_amendment_is_locked():
    if B.LOCK6.exists():
        pytest.skip("amendment 2 is locked")
    from mccormick.prereg import NotPermitted
    with pytest.raises(NotPermitted, match="amendment 2"):
        B.check_locks()
