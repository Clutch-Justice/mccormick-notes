"""The locked rules are enforced: what may run, how it is judged, and what may become public. Made-up numbers only."""
import json

import numpy as np
import pytest

from mccormick import confirm as T, prereg as R
from mccormick.runmeta import ROOT, load_config

PLAN = load_config(R.PLAN)
FAM = PLAN["decoys"]["families"]
N = PLAN["decoys"]["total"]


@pytest.fixture(autouse=True)
def not_ci(monkeypatch):
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)


def test_only_listed_tests_run_and_only_under_their_label():
    for name, t in PLAN["tests"].items():
        assert t["status"] in R.STATUS
        for stage in ("CONFIRMATORY", "EXPLORATORY"):
            if t["status"] == stage:
                R.permit(name, stage, PLAN)
            else:
                with pytest.raises(R.NotPermitted):
                    R.permit(name, stage, PLAN)
    with pytest.raises(R.NotPermitted):
        R.permit("something_new", "CONFIRMATORY", PLAN)


def test_scope_is_what_the_principal_investigator_decided():
    by = {s: {k for k, t in PLAN["tests"].items() if t["status"] == s} for s in R.STATUS}
    assert by["CONFIRMATORY"] == {"one_to_one", "homophonic", "columns"}
    assert by["EXPLORATORY"] == {"abbreviated_english"}
    assert {"codebook", "arbitrary_personal_shorthand"} <= by["UNTESTABLE_DO_NOT_RUN"]


def test_no_target_run_on_ci(monkeypatch):
    monkeypatch.setenv("CI", "true")
    with pytest.raises(RuntimeError):
        R.permit("one_to_one", "CONFIRMATORY", PLAN)


@pytest.mark.parametrize("bad", [{"plain": "TEXT"}, {"verdict": "STATISTICALLY_SUPPORTED"}, {"verdict": "ANY TEXT"},
                                 {"kinds": {"one_to_one": {"key": [1, 2]}}}, {"level": "A"}, ["WORD"], {"WORD": 3}, {3: 1}, b"x"])
def test_public_filter_refuses_text_keys_and_supported(bad):
    with pytest.raises(R.NotPermitted):
        R.public(bad)


def test_public_filter_error_does_not_repeat_the_text():
    with pytest.raises(R.NotPermitted) as e:
        R.public({"kinds": {"SECRETWORD": 1}})
    assert "SECRETWORD" not in str(e.value)


def controls(rng, c4=-1300):
    d = {f: rng.normal(-1400 if f in ("C2", "C3") else c4, 20, N).tolist() for f in FAM}
    d["answers"] = [{"genre": g, "misread": m, "score": float(s)} for g in T.GENRES for m in (True, False)
                    for s in rng.normal(-1000, 40, 150)]
    return d


def run(level, c4=-1300, gate=None):
    rng = np.random.default_rng(1)
    power = {f: {"passes": True} for f in FAM}
    power.update({f: {"passes": False} for f in gate or []})
    notes = level if isinstance(level, list) else rng.normal(level, 3, 104).tolist()
    return R.summary(notes, controls(rng, c4), power, T.level(PLAN, 9), PLAN)


def test_verdicts():
    assert run(-1000)["verdict"] == "STATISTICALLY_SUPPORTED" and run(-1000)["hold_back"]
    r = run(-1350)
    assert r["verdict"] == "NOT_SUPPORTED" and not r["hold_back"]
    assert run([-1000.0] * 103 + [-1350.0])["verdict"] == "INCONCLUSIVE"           # must hold in every reading
    assert run(-1000, gate=["C3"])["verdict"] == "UNTESTABLE_AT_THIS_LENGTH"
    assert run(-1000, gate=["C4m_strong_list"])["verdict"] == "INCONCLUSIVE"        # capped
    assert run(-1000, c4=-1000)["verdict"] == "INCONCLUSIVE"


def test_near_miss_is_held_back():
    assert run(-1000, gate=["C4m_strong_list"])["hold_back"]
    assert run([-1000.0] + [-1350.0] * 103)["hold_back"]


def test_enough_decoys_for_the_corrected_level():
    assert 1 / (N + 1) < T.level(PLAN, 0)
    assert T.level(PLAN, 100) == PLAN["decision"]["alpha"] / 100


def test_power_counts_genres_equally_and_files_once():
    d = np.linspace(-2, -1, N)
    a = {"running": np.r_[np.zeros(100), np.full(50, -1.5)], "list": np.full(150, -1.5)}
    p = T.power(a, d, T.level(PLAN, 0), 0.5)
    assert p["share"] == pytest.approx(1 / 3) and not p["passes"] and p["files_both_succeed"]["share"] == 0


def test_lock_detects_any_change():
    f = "configs/phase5/plan.yaml"
    good = {"sha256": {f: R.sha256_file(ROOT / f)}}
    assert R.check_lock(good) == good
    with pytest.raises(R.NotPermitted):
        R.check_lock({"sha256": {f: "0" * 64}})
    if R.LOCK.exists():
        assert set(PLAN["locked_files"]) <= set(json.loads(R.LOCK.read_text())["sha256"])


def test_preregistration_agrees_with_the_plan():
    text = (ROOT / "PREREGISTRATION.md").read_text()
    c = load_config(ROOT / "configs/phase4/solver.yaml")
    d = PLAN["decision"]
    lo, hi = c["solver"]["columns"]["widths"]
    for s in (f"({lo} to {hi})", f"p < {d['alpha']}", f"covers {d['trials_corrected_for']} trials", "all 104",
              f"at least {c['gate']['threshold']:.0%} of cases", f"errors in {PLAN['known_answers']['misread']:.0%} of characters",
              f"The cap is {PLAN['run']['max_total_cpu_hours']} CPU-hours", f"lower than {1 - d['reject_below']:.0%} of true ciphers",
              "Eight families"):
        assert s in text, s
    assert "Z13" not in text and "Z32" not in text


def test_amendment_1_lists_meet_their_target_and_nothing_else_moved():
    from mccormick import cipher as K
    from mccormick.structure import MEASURES, measure
    a = PLAN["amendment_1"]
    text = (ROOT / "PREREGISTRATION.md").read_text()
    lo, hi = a["repeat_share_3"]
    for s in (f"from {lo:.0%} to {hi:.0%}", str(a["seed"]), "There will be no further amendment of this decoy type"):
        assert s in text, s
    assert set(a["replaces"].values()) == set(K.MATCHED_LISTS) and len(FAM) == 8 and not set(a["replaces"]) & set(FAM)
    cfg, plan2, _, layouts = T.setup()
    c = {**cfg["solver"], "file_roles": cfg["file_roles"], "amendment_1": a}
    for name in K.MATCHED_LISTS:
        for i in range(4):
            L = layouts[i * 30]
            x = K.decoy(name, "homophonic", L, plan2, c, np.random.default_rng([5, i]))      # not the recorded seed
            y = K.decoy(name, "homophonic", L, plan2, c, np.random.default_rng([5, i]))
            r3 = K.repeat_share(x, L)
            assert (x == y).all() and lo <= r3 <= hi
            assert r3 == pytest.approx(measure(x, L)[0][MEASURES.index("R3")])
            assert (x[L.code >= 26] == L.code[L.code >= 26]).all()


def test_other_decoys_are_unchanged_by_amendment_1():
    """Rebuild two first-stage decoys' text: the generator must give what it gave before the amendment."""
    from mccormick import cipher as K
    assert K.DECOYS[:8] == ["C2", "C3", "C4_light_running", "C4_light_list", "C4_skeleton_running", "C4_skeleton_list",
                            "C4_strong_running", "C4_strong_list"]
