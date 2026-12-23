"""Phase 6 EXPLORATORY abbreviated-English test on the notes. Principal investigator's Mac only, once, after the gate.

No word is ever worked out or written, not even privately. If any reading passes, everything is held back."""
import json
import sys
from pathlib import Path

import numpy as np
from joblib import Parallel, delayed

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mccormick import abbrev as B, confirm as T, ledger, prereg as R  # noqa: E402
from mccormick.guard import private_path, refuse_on_ci  # noqa: E402
from mccormick.runmeta import ROOT, Run, config_hash, load_config, now_iso, parse_args  # noqa: E402

GATE = ROOT / "results/phase6/controls/gate.json"
PUBLIC = ROOT / "results/phase6/exploratory.json"


def reading(s, i, seed):
    cfg, *_, lay = B.setup()
    g, t = lay[i], B.table(s)
    r = B.test(g, t, cfg["test"]["shuffles"], cfg["test"]["batch"], [seed, B.STRENGTHS.index(s), i])
    X = B.shuffles(g, True, 20, i)[:, g.copy]
    return {**r, **B.ambiguity_numbers(t, g), "share_fit_shuffles": float(np.mean([t.ambiguity(g.with_letters(x.astype(int)))["share_fit"] for x in X]))}


def main() -> None:
    refuse_on_ci("the Phase 6 exploratory test")
    args = parse_args()
    B.check_locks()
    plan, plan5 = load_config(B.PLAN6), load_config(R.PLAN)
    R.permit("abbreviated_english", "EXPLORATORY", plan5)
    if args.config.resolve() != B.PLAN6 or args.seed != plan["seeds"]["notes"]:
        raise SystemExit("use the locked Phase 6 plan and its seed for the notes")
    if PUBLIC.exists() or private_path("phase6/run.json").exists():
        raise SystemExit("already run; the plan allows one run")
    gate = json.loads(GATE.read_text())
    if gate["meta"]["status"] != "complete" or gate["meta"]["git"]["dirty"]:
        raise RuntimeError("the gate is not clean and complete")
    ran = [s for s in B.STRENGTHS if gate["result"]["strengths"][s]["passes"]]
    with Run("phase6_exploratory", args, plan, out_path=private_path("phase6/run.json")) as run:
        if run.meta["git"]["dirty"]:
            raise RuntimeError("commit everything before running the notes")
        lev = T.level(plan5, ledger.denominator(ledger.read_rows()) + len(ran))
        out, held = {s: {"outcome": "UNTESTABLE_AT_THIS_LENGTH"} for s in B.STRENGTHS if s not in ran}, False
        for s in ran:
            rows = Parallel(plan["workers"])(delayed(reading)(s, i, args.seed) for i in range(len(B.setup()[4])))
            out[s] = B.summary(rows, lev)
            held |= out[s]["readings_passing"] > 0
        run.result.update({"kinds": out, "level": lev})
    rows = [{"trial_id": f"P6-{s}", "timestamp": now_iso(), "phase": "6", "cipher": "both", "method": f"exploratory_abbreviated_{s}",
             "parameters_hash": f"{config_hash(plan)[:16]}:{s}", "transcription_variant": "all_readings", "corpus": "Brown",
             "seed": str(args.seed), "git_commit": run.meta["git"]["commit"], "result_file": "results/phase6/exploratory.json",
             "status": "complete"} for s in ran]
    if held:
        R.hold("phase6/held_ledger_rows.json", {"rows": rows})
        print("HELD: tell the principal investigator now. Nothing public was written. Do not commit, push or continue.")
        return
    PUBLIC.parent.mkdir(parents=True, exist_ok=True)
    PUBLIC.write_text(json.dumps({"meta": run.meta, "config": plan, "result": B.public({"kinds": out, "level": lev})}, indent=2) + "\n")
    ledger.append(rows)
    print("Done. EXPLORATORY statistics are in results/phase6/exploratory.json.")


if __name__ == "__main__":
    main()
