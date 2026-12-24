import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "experiments"), str(ROOT / "src")]
import phase8_error_rates as E  # noqa: E402
from mccormick import confirm as T  # noqa: E402


def test_unit_is_the_phase5_construction_at_its_error_rate():
    """At 5% it must give exactly what the locked code gives for the same seed."""
    a = E.unit("one_to_one", 0.05, "list", 3, 7)["score"]
    assert abs(a - T.known_answer("one_to_one", "list", 3, True, [7])["score"]) < 1e-5


def test_rerun_outcomes_follow_the_plan():
    import phase8_rerun as R
    old, new = {"passes": True, "share": .55}, {"passes": False, "share": .45, "threshold": .5}
    assert R.label(old, {**new, "passes": True}, .1) == "same"
    assert R.label(old, new, .1) == "close_call"
    assert R.label({**old, "share": .9}, new, .1) == "not_reproduced"
    fa = {"passes": False, "share": .99, "threshold": .5, "false_alarm": .3, "false_alarm_limit": .1}
    assert R.label({"passes": True, "share": .99, "false_alarm": .09}, fa, .03) == "not_reproduced"
    assert R.label({"passes": True, "share": .99, "false_alarm": .09}, {**fa, "false_alarm": .11}, .03) == "close_call"


def test_rerun_seeds_are_new_and_distinct():
    import phase8_rerun as R
    seeds = list(R.load_config(R.PLAN)["seeds"].values())
    used = {r["seed"] for r in __import__("csv").DictReader(open(ROOT / "registers/trial_ledger.csv"))}
    assert len(set(seeds)) == len(seeds) and not {str(s) for s in seeds} & used
    assert len(R.originals()["p2"]) + len(R.originals()["p4"]) + len(R.originals()["p5"]) + len(R.originals()["p6"]) == 43
