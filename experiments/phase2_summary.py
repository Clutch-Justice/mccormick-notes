"""Counts and descriptive ranges from the Phase 2 comparison, for the report. Computes nothing new on the notes."""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mccormick.runmeta import ROOT, Run, load_config, parse_args  # noqa: E402


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    with Run("phase2_summary", args, cfg) as run:
        comp = json.loads((ROOT / cfg["comparison"]).read_text())
        gate = json.loads((ROOT / cfg["gate"]).read_text())["result"]["gate"]
        fam = comp["result"]["families"]
        big = cfg["descriptive_z"]
        run.result.update({
            "families": len(fam), "tested": sum(f["verdict"] != "untestable_at_this_length" for f in fam.values()),
            "verdicts": dict(Counter(f["verdict"] for f in fam.values())),
            "p_floor": 1 / (comp["config"]["test"]["replicates"] + 1),
            "weakest_kind_power": {f: min(g["by_kind"].values(), key=lambda x: x["rate"])["rate"]
                                   for f, g in gate.items() if f in ("C1", "C2", "C3")},
            "far_from_decoys_in_every_reading": {
                f: {"higher": [m for m, z in x["z_range"].items() if z[0] > big],
                    "lower": [m for m, z in x["z_range"].items() if z[1] < -big]}
                for f, x in fam.items() if "z_range" in x}})


if __name__ == "__main__":
    main()
