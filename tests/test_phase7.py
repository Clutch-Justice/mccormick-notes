import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "experiments"), str(ROOT / "src")]
import target_phase7_audit as A  # noqa: E402


def test_hidden_forms_follow_the_stated_rules():
    assert A.hidden_forms("HELLO") == {"HLOE", "ELSE"}   # the author's own example


def test_words_per_form():
    r = A.words_per_form(["CAT", "CUT", "DOG"])
    assert r["words"] == 3 and r["most_words_for_one_form"] == 2


def test_register_holds_no_readings():
    rows = list(csv.DictReader(open(ROOT / "registers/prior_claims.csv")))
    assert len({r["id"] for r in rows}) == len(rows)
    assert all(r["plaintext"] == "not recorded" for r in rows)
    assert all(r["classification"] in A.CLASSES and r["classification"] != "POTENTIALLY SUPPORTED" for r in rows)
