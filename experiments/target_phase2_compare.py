"""Phase 2: compare the notes with each decoy family, in every reading. Runs on the principal investigator's Mac only.

System-level statistics only. Families that failed the power gate are recorded as untestable and not compared."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mccormick import families as F, ledger, phase2 as P  # noqa: E402
from mccormick.guard import refuse_on_ci  # noqa: E402
from mccormick.runmeta import ROOT, Run, config_hash, git_commit, now_iso, parse_args, sha256_file  # noqa: E402
from mccormick.structure import MEASURES, measure  # noqa: E402

CONTROLS = ROOT / "results/phase2/controls"


def verdict(ps, alpha):
    if all(p <= alpha for p in ps):
        return "distinguishable"
    return "not_distinguishable" if all(p > alpha for p in ps) else "depends_on_reading"


def main() -> None:
    refuse_on_ci("the Phase 2 comparison")
    args = parse_args()
    plan = P.load_plan()
    if args.config.resolve() != P.PLAN or args.seed != plan["seed"]:
        raise SystemExit("use the frozen plan and its seed")
    gate = json.loads((CONTROLS / "gate.json").read_text())
    if gate["meta"]["status"] != "complete" or gate["meta"]["git"]["dirty"] or gate["result"]["problems"]:
        raise RuntimeError("the control run is not clean and complete")
    if sha256_file(CONTROLS / "references.json") != gate["result"]["references_sha256"]:
        raise RuntimeError("references.json does not match the control run")
    refs = json.loads((CONTROLS / "references.json").read_text())
    alpha = P.threshold(plan)
    with Run("phase2_compare", args, plan, out_path=ROOT / "results/phase2/comparison.json") as run:
        if run.meta["git"]["dirty"]:
            raise RuntimeError("commit the code before comparing the notes")
        vals = {}
        for name, lines in P.readings(plan):
            L = P.layout(lines)
            vals[name] = measure(L.code, L)[0]
        frozen, out = plan["readings"]["frozen"], {}
        for f in F.FAMILIES:
            if not gate["result"]["gate"][f]["passes"]:
                out[f] = {"verdict": "untestable_at_this_length"}
                continue
            t = {n: P.test(v, refs[f][n]) for n, v in vals.items()}
            ps = [x["p"] for x in t.values()]
            zs = {m: [x["z"][m] for x in t.values()] for m in MEASURES}
            out[f] = {"verdict": verdict(ps, alpha), "readings": len(ps),
                      "readings_below_alpha": sum(p <= alpha for p in ps), "p_min": min(ps), "p_max": max(ps),
                      "p_frozen": {n: t[n]["p"] for n in frozen},
                      "z_range": {m: [min(z), max(z)] for m, z in zs.items()},
                      "largest_measure_reconciled": max(MEASURES, key=lambda m: abs(t["reconciled"]["z"][m]))}
        run.result.update({"alpha_corrected": alpha, "families": out,
                           "measures": {m: {**{n: float(vals[n][i]) for n in frozen},
                                            "min": float(min(v[i] for v in vals.values())),
                                            "max": float(max(v[i] for v in vals.values()))}
                                        for i, m in enumerate(MEASURES)}})
    h, g, now = config_hash(plan)[:16], git_commit()["commit"], now_iso()
    base = {"timestamp": now, "phase": "2", "parameters_hash": h, "corpus": "Brown (C4, C5)", "seed": str(args.seed),
            "git_commit": g, "status": "complete"}
    rows = [{**base, "trial_id": "P2-CONTROLS", "cipher": "control:phase2", "method": "decoy_references_and_power_gate",
             "transcription_variant": "all_readings", "git_commit": gate["result"]["chunk_commit"],
             "result_file": "results/phase2/controls/gate.json"}]
    rows += [{**base, "trial_id": f"P2-{f}", "cipher": "both", "method": f"structure_vs_{f}",
              "parameters_hash": f"{h}:{f}", "transcription_variant": "all_readings",
              "result_file": "results/phase2/comparison.json"}
             for f, r in out.items() if r["verdict"] != "untestable_at_this_length"]
    ledger.append(rows)


if __name__ == "__main__":
    main()
