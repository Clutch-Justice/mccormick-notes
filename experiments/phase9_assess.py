"""Phase 9: choose the final classification by the fixed steps in configs/phase9/RULES.md. Reads public result files and
registers only. Safe anywhere: it does not solve, score or read the notes."""
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mccormick import ledger  # noqa: E402
from mccormick.runmeta import ROOT, Run, load_config, parse_args  # noqa: E402

LABELS = ("READ AND CONFIRMED BY THE FBI", "READING STATISTICALLY SUPPORTED (REFERRED)", "SYSTEM PARTLY IDENTIFIED",
          "NO CONSISTENT SYSTEM", "SYSTEM NOT RECOVERABLE FROM AVAILABLE TEXT")


def load(rel):
    p = ROOT / rel
    return json.loads(p.read_text())["result"] if p.exists() else None


def classify(confirmed, p5, p6, repeat, p2, gate2, structureless):
    """Returns (label, the answer at each step). p5 or p6 is None when its public file does not exist: a held result."""
    supported = p5 is None or any(v["verdict"] == "STATISTICALLY_SUPPORTED" for v in p5["kinds"].values())
    positive = p6 is None or any(v["outcome"] not in ("NOT_DETECTED", "UNTESTABLE_AT_THIS_LENGTH") for v in p6["kinds"].values())
    partly = positive and repeat is not None and repeat["comparison"]["agrees"]
    gated = all(gate2["gate"][f]["passes"] for f in structureless)
    same_as_structureless = gated and all(p2["families"][f]["readings_below_alpha"] == 0 for f in structureless)
    steps = {"confirmed_by_the_fbi": confirmed, "reading_supported": supported, "system_partly_identified": partly,
             "indistinguishable_from_structureless_strings": same_as_structureless}
    return LABELS[[*steps.values(), True].index(True)], steps


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    with Run(cfg["experiment"], args, cfg) as run:
        p5, p6, rep = load("results/phase5/confirmatory.json"), load("results/phase6/exploratory.json"), load("results/phase8/repeat.json")
        p2, gate2 = load("results/phase2/comparison.json"), load("results/phase2/controls/gate.json")
        label, steps = classify((ROOT / "registers/fbi_confirmation.md").exists(), p5, p6, rep, p2, gate2, cfg["structureless"])
        rows = ledger.read_rows()
        ledger.validate(rows)
        find = list(csv.DictReader(open(ROOT / "registers/review_findings.csv")))
        words = {f: len((ROOT / "reports" / f).read_text().split()) for f in ("public_summary.md",) if (ROOT / "reports" / f).exists()}
        run.result.update({
            "classification": label, "steps": steps,
            "sensitive_finding": p5 is None or p6 is None or rep is None,
            "structureless_readings_different": {f: p2["families"][f]["readings_below_alpha"] for f in cfg["structureless"]},
            "counted_trials": ledger.denominator(rows), "ledger_rows": len(rows),
            "runs_on_the_notes": sum(ledger.is_target(r) for r in rows),
            "open_findings": sum(r["response"] == "OPEN" for r in find),
            "summary_words": words.get("public_summary.md"), "summary_word_limit": cfg["summary_word_limit"],
            "summary_within_limit": None if not words else words["public_summary.md"] < cfg["summary_word_limit"]})


if __name__ == "__main__":
    main()
