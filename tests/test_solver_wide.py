"""Vendored solver over the wide alphabet, and independence from how work is split."""
import importlib.util

import numpy as np
import pytest

from mccormick.runmeta import ROOT, load_config

spec = importlib.util.spec_from_file_location("selftest", ROOT / "experiments/phase0_selftest.py")
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)
CFG = load_config(ROOT / "configs/phase0/selftest.yaml")
CFG = {**CFG, "solver": {**CFG["solver"], "restarts": 6, "sweeps": 30}}


@pytest.mark.parametrize("kind", list(CFG["replicates"]))
def test_replicate_is_repeatable_and_order_free(kind):
    a = [S.solve_one(CFG, 7, kind, r)[0] for r in (0, 1)]
    b = [S.solve_one(CFG, 7, kind, r)[0] for r in (1, 0)]
    assert a == b[::-1] and a[0]["output_sha256"] != a[1]["output_sha256"]


def test_solver_reads_a_wide_alphabet_cipher():
    """On a long, easy synthetic cipher the search scores at least as well as the truth (the protocol's criterion).

    Needs far more search than Zodiac's 26-letter runs: 12 restarts x 100 sweeps read nothing (2026-12-22). The accuracy
    floor is 0.8, lowered from a first draft's 0.9: digits are near-interchangeable to the model, so a key that scores
    as well as the truth can still swap some of them."""
    ab, lm, freq, _ = S.build_model(CFG)
    truth = S.synthetic.text(np.random.default_rng(99), ab.normalise, 400)
    assert any(c.isdigit() for c in truth) and set(truth) & set("()-/.,:'&$#+")
    ct = S.decoys.encipher(ab.encode(truth), ab.size, "monoalphabetic", np.random.default_rng(1), freq, (60, 90))
    res = S.P.solve(S.P.to_ids(ct.tolist()), "monoalphabetic", lm, np.random.default_rng(2), 24, 300, 0.05, 0.0025, "batched")
    b = max(res, key=lambda r: r.score)
    assert b.score >= lm.score_str(truth) - 1e-9
    assert np.mean([x == y for x, y in zip(b.plaintext, truth)]) > 0.8
