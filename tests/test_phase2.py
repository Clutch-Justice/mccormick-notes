import itertools
import math
from collections import Counter

import numpy as np
import pytest

from mccormick import families as F
from mccormick import phase2 as P
from mccormick.structure import CODE, MEASURES, layout, measure

LINES = [("P1.01", "(ABC-ABC)DE12"), ("P1.02", "ABCDE?FA"), ("P2.01", "XABCDEA"), ("P2.02", "(QQ)AB/3")]
L = layout(LINES)
PLAN = P.load_plan()
HAVE = (P.ROOT / PLAN["corpus"]["file"]).exists()


def H(items):
    c = Counter(items)
    n = sum(c.values())
    return -sum(v / n * math.log2(v / n) for v in c.values())


def brute(lines):
    """Independent, slow version of every measure except BD."""
    ch, runs = [], []
    for lid, t in lines:
        cur, inside = [], False
        g = [i for i, c in enumerate(t) if c in CODE]
        for i, c in enumerate(t):
            if c in "()":
                inside = c == "("
            if c in CODE:
                cur.append(c)
                nxt = t[i + 1:].find(")")
                ch.append((c, lid[1], i == g[0], i == g[-1], inside and t[i - 1] == "(", inside and nxt == 0))
            else:
                runs.append((lid[1], cur)); cur = []
        runs.append((lid[1], cur))
    gr = lambda k, pg=None: [tuple(r[i:i + k]) for p, r in runs for i in range(len(r) - k + 1) if pg in (None, p)]  # noqa: E731
    cond = lambda k: H(gr(k)) - H([x[:-1] for x in gr(k)])  # noqa: E731
    mi = lambda j: H([c[0] for c in ch]) + H([c[j] for c in ch]) - H([(c[0], c[j]) for c in ch])  # noqa: E731
    r = lambda k: 1 - len(set(gr(k))) / len(gr(k))  # noqa: E731
    one = set(gr(3, "1"))
    return {"R3": r(3), "R5": r(5), "H1": H([c[0] for c in ch]), "H2": cond(2), "H3": cond(3), "PU": mi(1), "LI": mi(2),
            "LF": mi(3), "GI": mi(4), "GF": mi(5), "PT": np.mean([x in one for x in gr(3, "2")])}


def test_measures_match_an_independent_calculation():
    m = dict(zip(MEASURES, measure(L.code, L)[0]))
    for k, v in brute(LINES).items():
        assert m[k] == pytest.approx(v, abs=1e-9), k


def test_measures_ignore_labels_and_batching():
    rng = np.random.default_rng(0)
    X = np.stack([rng.permutation(L.code) for _ in range(5)])
    assert np.allclose(measure(X, L), measure(rng.permutation(36)[X], L))
    assert np.allclose(measure(X, L)[3], measure(X[3], L)[0])


def test_pair_shuffle_keeps_pairs_and_is_uniform():
    x = np.array([0, 1, 0, 2, 0, 1, 2, 1, 0])
    want = Counter(zip(x, x[1:]))
    legal = {y for y in itertools.product(range(3), repeat=9) if Counter(zip(y, y[1:])) == want and y[0] == 0}
    rng = np.random.default_rng(1)
    got = Counter(tuple(F.pair_shuffle(x, rng).tolist()) for _ in range(6000))
    assert set(got) == legal
    e = 6000 / len(legal)
    chi = sum((v - e) ** 2 / e for v in got.values())
    assert chi < len(legal) + 5 * math.sqrt(2 * len(legal))


def test_shuffles_keep_what_they_promise():
    rng = np.random.default_rng(0)
    assert set(F.shuffle("C1", L.code, L.page, rng)) <= set(L.code)
    for p in (1, 2):
        y = F.shuffle("C2", L.code, L.page, rng)
        assert Counter(y[L.page == p]) == Counter(L.code[L.page == p])


def test_abbreviation_rules():
    assert F.abbreviate("APPLE", "skeleton") == "APL" and F.abbreviate("LETTER", "skeleton") == "LTR"
    assert F.abbreviate("PHONE", "strong") == "FN" and F.abbreviate("KNIGHTS", "strong") == "NTS"
    assert F.abbreviate("CENTURIES", "strong") == "SNTR"


def test_p_value_and_reference():
    M = np.random.default_rng(0).normal(size=(2000, 12))
    ref = P.reference(M)
    assert P.p_value(1e9, ref) == 1 / 2001 and P.p_value(0, ref) == pytest.approx(1, abs=0.01)
    T = np.sort(np.abs(P.z(M, M.mean(0), M.std(0, ddof=1))).max(1))
    assert P.p_value(T[1000], ref) == pytest.approx(0.5, abs=0.01)
    M[:, 2] = 4.0
    assert P.test(np.r_[0, 0, 9.0, np.zeros(9)], P.reference(M))["z"]["H1"] == 0


def test_readings_only_use_defensible_options():
    r = P.readings(PLAN)
    assert len(r) == 104 and len({x[0] for x in r}) == 104
    assert P.readings(PLAN)[50] == r[50]


@pytest.mark.skipif(not HAVE, reason="Brown corpus not present")
@pytest.mark.parametrize("family", F.C4 + F.C5)
def test_imitations_fit_the_layout(family):
    Lr = layout(P.readings(PLAN)[3][1])
    rng = np.random.default_rng(0)
    x, matched = F.make(family, Lr, rng, PLAN)
    assert len(x) == Lr.n
    if "homophonic" in family:
        assert len(np.unique(x)) <= len(np.unique(Lr.code))
    else:
        d = Lr.code >= 26
        assert (x[d] == Lr.code[d]).all() and (x[~d] < 26).all()
    assert (F.make(family, Lr, np.random.default_rng(0), PLAN)[0] == x).all()


@pytest.mark.skipif(not HAVE, reason="Brown corpus not present")
def test_positive_and_decoy_files_do_not_overlap():
    w = F.brown_words(PLAN["corpus"]["file"], PLAN["corpus"]["sha256"])
    a, b = F.files("positive", w), F.files("decoy", w)
    assert not set(a) & set(b) and len(a) + len(b) == 500 and len(a) >= 40


def _controls():
    import importlib.util
    s = importlib.util.spec_from_file_location("phase2_controls", P.ROOT / "experiments/phase2_controls.py")
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def test_pooled_counts_each_file_once():
    C = _controls()
    rows = [{"file": "a", "h": 1}, {"file": "a", "h": 0}, {"file": "b", "h": 1}]
    g = C.pooled(rows, lambda x: x["h"])
    assert g["clusters"] == 2 and g["rate"] == 0.75 and g["ci95"][0] < 0.75 < g["ci95"][1]


@pytest.mark.skipif(not HAVE, reason="Brown corpus not present")
def test_units_are_reproducible_and_within_a_kind_files_are_distinct():
    C = _controls()
    a, b = (C.unit(PLAN, PLAN["seed"], "power", 83, 20)[0] for _ in range(2))
    assert a == b
    n = len(F.files("positive", F.brown_words(PLAN["corpus"]["file"], PLAN["corpus"]["sha256"])))
    assert n >= PLAN["power_gate"]["positives_per_kind"]


def test_plan_can_be_stored_in_a_result_file():
    import json
    json.dumps(PLAN)
