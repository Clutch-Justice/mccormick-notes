"""Phase 8: count the findings register and log the error-rate control run once."""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mccormick import ledger  # noqa: E402
from mccormick.runmeta import ROOT, Run, config_hash, load_config, now_iso, parse_args  # noqa: E402


def main():
    args = parse_args()
    cfg = load_config(args.config)
    with Run(cfg["experiment"], args, cfg) as run:
        rows = list(csv.DictReader(open(ROOT / "registers/review_findings.csv")))
        key = lambda s: s.replace(", ", "_").replace(" ", "_")      # noqa: E731
        run.result.update({"findings": len(rows), "severity": dict(Counter(r["severity"] for r in rows)),
                           "response": {"REJECTED": 0, **Counter(key(r["response"]) for r in rows)},
                           "by_several_reviewers": sum("," in r["reviewers"] for r in rows), "reviewers": len({x for r in rows for x in r["reviewers"].split(",")})})
    if not any(r["trial_id"] == "P8-ERROR-RATES" for r in ledger.read_rows()):
        e = json.loads((ROOT / "results/phase8/error_rates.json").read_text())
        ledger.append([{"trial_id": "P8-ERROR-RATES", "timestamp": now_iso(), "phase": "8", "cipher": "control:phase8",
                        "method": "error_rate_check_one_to_one", "parameters_hash": config_hash(e["config"])[:16],
                        "transcription_variant": "all_readings_layout_only", "corpus": "Brown", "seed": str(e["meta"]["seed"]),
                        "git_commit": e["meta"]["git"]["commit"], "result_file": "results/phase8/error_rates.json", "status": "complete"}])


if __name__ == "__main__":
    main()
