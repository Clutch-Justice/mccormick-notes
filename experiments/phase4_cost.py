"""Projected cost of the Phase 5 control and note runs, from the solver gate's timings on this Mac."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mccormick.runmeta import ROOT, Run, load_config, parse_args  # noqa: E402


def main():
    args = parse_args()
    cfg = load_config(args.config)
    kinds = json.loads((ROOT / "results/phase4/solver_gate.json").read_text())["result"]["kinds"]
    cpu = {k: v["cpu_seconds_per_solve"] for k, v in kinds.items() if v["passes"]}
    d, a, m = cfg["decoys"], cfg["known_answers"], cfg["run"]["matrix"]
    fam, files = len(d["families"]), next(iter(kinds.values()))["genres"]["running"]["n"]
    with Run("phase4_cost", args, {**cfg, "output": "phase4/cost.json"}) as run:
        t = sum(cpu.values()) / 3600
        first = t * (fam * d["first_stage"] + files * len(a["genres"]) * 2)
        rest = t * fam * (d["total"] - d["first_stage"])
        run.result.update({"first_stage_cpu_hours": first, "rest_cpu_hours_at_most": rest, "total_at_most": first + rest,
                           "total_with_margin": (first + rest) * m["safety"], "budget": cfg["run"]["max_total_cpu_hours"],
                           "within_budget": (first + rest) * m["safety"] <= cfg["run"]["max_total_cpu_hours"],
                           "decoys_solved_at_most": len(cpu) * fam * d["total"],
                           "notes_minutes_on_mac": t * 60 * 104 / cfg["workers"]})


if __name__ == "__main__":
    main()
