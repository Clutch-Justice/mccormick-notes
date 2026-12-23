"""Phase 5 confirmatory test of simple letter ciphers on the notes. Principal investigator's Mac only.

Everything goes to private/ first. Public files are written only if no kind has to be held back
(PREREGISTRATION.md section 1), and hold numbers only."""
import json
import sys
from pathlib import Path

from joblib import Parallel, delayed

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mccormick import cipher as K, confirm as T, ledger, prereg as R  # noqa: E402
from mccormick.guard import private_path, refuse_on_ci  # noqa: E402
from mccormick.runmeta import ROOT, Run, config_hash, load_config, now_iso, parse_args  # noqa: E402

GATE = ROOT / "results/phase4/solver_gate.json"
CONTROLS = ROOT / "results/phase5/controls"
PUBLIC = ROOT / "results/phase5/confirmatory.json"


def main() -> None:
    refuse_on_ci("the Phase 5 confirmatory test")
    args = parse_args()
    R.check_lock()
    plan = load_config(R.PLAN)
    if args.config.resolve() != R.PLAN or args.seed != plan["seeds"]["notes"]:
        raise SystemExit("use the locked plan and its seed for the notes")
    if PUBLIC.exists() or private_path("phase5/run.json").exists():
        raise SystemExit("already run; the plan allows one run")
    solver = json.loads(GATE.read_text())["result"]["kinds"]
    controls = json.loads((CONTROLS / "gate_rest.json").read_text())
    scores = json.loads((CONTROLS / "scores_rest.json").read_text())
    if controls["meta"]["status"] != "complete" or controls["meta"]["git"]["dirty"]:
        raise RuntimeError("the control run is not clean and complete")
    n = len(T.setup()[3])
    with Run("phase5_confirmatory", args, plan, out_path=private_path("phase5/run.json")) as run:
        if run.meta["git"]["dirty"]:
            raise RuntimeError("commit everything before running the notes")
        T.model()
        ran = [k for k in K.KINDS if solver[k]["passes"]
               and all(controls["result"]["power"][k][f]["passes"] for f in plan["decision"]["required_families"])]
        lev = T.level(plan, ledger.denominator(ledger.read_rows()) + len(ran))
        out = {k: {"verdict": "UNTESTABLE_AT_THIS_LENGTH"} for k in K.KINDS if k not in ran}
        for k in ran:
            R.permit(k, "CONFIRMATORY", plan)
            rows = Parallel(plan["workers"])(delayed(T.reading)(k, i, [args.seed]) for i in range(n))
            R.hold(f"phase5/{k}.json", {"rows": rows})
            out[k] = R.summary([r["score"] for r in rows], scores[k], controls["result"]["power"][k], lev, plan)
        run.result.update({"kinds": out, "level": lev})
    held = any(v["verdict"] == "STATISTICALLY_SUPPORTED" or v.pop("hold_back", False) for v in list(out.values()))
    base = {"timestamp": now_iso(), "phase": "5", "cipher": "both", "transcription_variant": "all_readings",
            "corpus": "Brown", "seed": str(args.seed), "git_commit": run.meta["git"]["commit"], "status": "complete",
            "result_file": "results/phase5/confirmatory.json"}
    rows = [{**base, "trial_id": f"P5-{k}", "method": f"simple_cipher_{k}", "parameters_hash": f"{config_hash(plan)[:16]}:{k}"}
            for k in ran]
    if held:
        R.hold("phase5/held_ledger_rows.json", {"rows": rows})
        print("HELD: tell the principal investigator now. Nothing public was written. Do not commit, push or continue.")
        return
    PUBLIC.parent.mkdir(parents=True, exist_ok=True)
    PUBLIC.write_text(json.dumps({"meta": run.meta, "config": plan, "result": R.public({"kinds": out, "level": lev})}, indent=2) + "\n")
    ledger.append(rows)
    print("Done. Public statistics are in results/phase5/confirmatory.json; readings stay in private/.")


if __name__ == "__main__":
    main()
