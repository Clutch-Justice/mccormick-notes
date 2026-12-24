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
