from collections import Counter

import numpy as np
import pytest

from mccormick import decoys as D
from zodiac import phase5 as P

LINES = [list("A(1/2)-B"), list("C3"), list("AABB.C-7")]


@pytest.mark.parametrize("family", D.FAMILIES)
def test_length_lines_and_character_set_match(family):
    rng = np.random.default_rng(0)
    for _ in range(100):
        out = D.make_decoy(family, LINES, rng)
        assert [len(x) for x in out] == [len(x) for x in LINES]
        got, want = Counter(D.flatten(out)), Counter(D.flatten(LINES))
        assert set(got) <= set(want)
        if family == "C1m_surjective":
            assert set(got) == set(want)
        if family == "C2_profile":
            assert got == want


@pytest.mark.parametrize("family", D.FAMILIES)
def test_same_draws_as_vendored(family):
    seq = D.flatten(LINES)
    ids = P.to_ids(seq)
    mine = D.make_decoy(family, [ids.tolist()], np.random.default_rng(5))[0]
    assert mine == P.make_control(family, seq, [], np.random.default_rng(5), {})["ids"].tolist()


@pytest.mark.parametrize("family", list(P.FAMILY_SPECS))
def test_encipher_equals_vendored_at_26_and_is_decipherable_at_48(family):
    freq = np.full(26, 1 / 26)
    pt = "THEREWERETWELVEBOXES"
    x = np.array([ord(c) - 65 for c in pt])
    a = D.encipher(x, 26, family, np.random.default_rng(1), freq, (26, 60))
    assert (a == P.encipher(pt, family, np.random.default_rng(1), freq, (26, 60))).all()
    y = np.random.default_rng(2).integers(0, 48, 400)
    ct = D.encipher(y, 48, family, np.random.default_rng(3), np.full(48, 1 / 48), (60, 90))
    period = P.FAMILY_SPECS[family][1]
    key = {}
    assert all(key.setdefault((i % period, c), v) == v for i, (c, v) in enumerate(zip(ct.tolist(), y.tolist())))


def test_reflow_and_encipher_reject_bad_input():
    with pytest.raises(ValueError):
        D.reflow([1, 2, 3], [2, 2])
    with pytest.raises(ValueError):
        D.encipher(np.array([30]), 26, "monoalphabetic", np.random.default_rng(0), np.ones(26), (26, 60))
    with pytest.raises(ValueError):
        D.make_decoy("nope", LINES, np.random.default_rng(0))
