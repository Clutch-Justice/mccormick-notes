import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "experiments"), str(ROOT / "src")]
import phase9_assess as A  # noqa: E402

S = ["C1", "C2", "C3"]
P5 = {"kinds": {"a": {"verdict": "NOT_SUPPORTED"}, "b": {"verdict": "INCONCLUSIVE"}}}
P6 = {"kinds": {"x": {"outcome": "NOT_DETECTED"}}}
REP = {"comparison": {"agrees": True}}
G = {"gate": {f: {"passes": True} for f in S}}


def p2(n):
    return {"families": {f: {"readings_below_alpha": n} for f in S}}


def test_each_step_of_the_classification():
    c = lambda *a: A.classify(*a, S)[0]      # noqa: E731
    assert c(False, P5, P6, REP, p2(104), G) == "SYSTEM NOT RECOVERABLE FROM AVAILABLE TEXT"
    assert c(True, P5, P6, REP, p2(104), G) == "READ AND CONFIRMED BY THE FBI"
    assert c(False, None, P6, REP, p2(104), G) == "READING STATISTICALLY SUPPORTED (REFERRED)"
    assert c(False, P5, None, REP, p2(104), G) == "SYSTEM PARTLY IDENTIFIED"
    assert c(False, P5, None, {"comparison": {"agrees": False}}, p2(104), G) == "SYSTEM NOT RECOVERABLE FROM AVAILABLE TEXT"
    assert c(False, P5, P6, REP, p2(0), G) == "NO CONSISTENT SYSTEM"
    weak = {"gate": {**G["gate"], "C3": {"passes": False}}}
    assert c(False, P5, P6, REP, p2(0), weak) == "SYSTEM NOT RECOVERABLE FROM AVAILABLE TEXT"


def test_final_reports_keep_the_rules():
    """Wording and privacy rules of the protocol, on the generated public reports, once they exist."""
    for name in ("public_summary.md", "technical_report.md"):
        p = ROOT / "reports" / name
        if not p.exists():
            continue
        text = p.read_text()
        for m in re.finditer(r"(?i)\b(cracked|solved|decoded)\b", text):
            assert re.search(r"(?i)\b(not|never|no one|nobody|cannot|none)\b[^.]{0,80}$", text[max(0, m.start() - 90):m.start()]), (name, m.group())
        assert "AI" in text and "private/" not in text.replace("`private/`", "")
    s = ROOT / "reports/public_summary.md"
    if s.exists():
        assert len(s.read_text().split()) < 1200
    a = ROOT / "results/phase9/assessment.json"
    if a.exists():
        r = json.loads(a.read_text())["result"]
        assert r["classification"] in A.LABELS and r["counted_trials"] == 12
