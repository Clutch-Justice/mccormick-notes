"""Phase 8 re-run, step 2: the two finished tests of the notes, repeated once with new seeds (configs/phase8/repeat.yaml).
Principal investigator's Mac only.

Stability check only: the first verdicts stand. Same locked functions, plans, control scores and level as the first runs.
Everything goes to private/ first. Public numbers are written only if nothing has to be held back."""
import json
import sys
from pathlib import Path

from joblib import Parallel, delayed

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import target_phase6_abbreviated as P6  # noqa: E402
from mccormick import abbrev as B, cipher as K, confirm as T, ledger, prereg as R  # noqa: E402
from mccormick.guard import private_path, refuse_on_ci  # noqa: E402
from mccormick.runmeta import ROOT, Run, config_hash, load_config, now_iso, parse_args  # noqa: E402

PLAN8 = ROOT / "configs/phase8/repeat.yaml"
FIRST5 = ROOT / "results/phase5/confirmatory.json"
FIRST6 = ROOT / "results/phase6/exploratory.json"
CONTROLS = ROOT / "results/phase5/controls"
PUBLIC = ROOT / "results/phase8/repeat.json"


def compare(first5, again5, first6, again6):
    """Six decisions, each the same word or not. Takes only values that have passed the public filters."""
    p5 = {k: {"first": first5[k]["verdict"], "again": again5[k]["verdict"]} for k in K.KINDS}
    p6 = {s: {"first": first6[s]["outcome"], "again": again6[s]["outcome"]} for s in B.STRENGTHS}
    same = [v["first"] == v["again"] for v in [*p5.values(), *p6.values()]]
    for v in [*p5.values(), *p6.values()]:
        v["same"] = v["first"] == v["again"]
    return {"phase5": p5, "phase6": p6, "decisions": len(same), "same": sum(same), "agrees": all(same)}


def main() -> None:
    refuse_on_ci("the Phase 8 repeat of the tests on the notes")
    args = parse_args()
    B.check_locks()
    cfg, plan5, plan6 = load_config(PLAN8), load_config(R.PLAN), load_config(B.PLAN6)
    if args.config.resolve() != PLAN8 or args.seed != cfg["seeds"]["notes"]:
        raise SystemExit("use configs/phase8/repeat.yaml and its seed for the notes")
    if PUBLIC.exists() or private_path("phase8/run.json").exists():
        raise SystemExit("already repeated; the rules allow one repeat")
    first5, first6 = json.loads(FIRST5.read_text())["result"], json.loads(FIRST6.read_text())["result"]
    solver = json.loads((ROOT / "results/phase4/solver_gate.json").read_text())["result"]["kinds"]
    controls = json.loads((CONTROLS / "gate_rest.json").read_text())
    scores = json.loads((CONTROLS / "scores_rest.json").read_text())
    gate6 = json.loads(P6.GATE.read_text())["result"]["strengths"]
    n = len(T.setup()[3])
    with Run("phase8_repeat", args, cfg, out_path=private_path("phase8/run.json")) as run:
        if run.meta["git"]["dirty"]:
            raise RuntimeError("commit everything before running the notes")
        T.model()
        ran5 = [k for k in K.KINDS if solver[k]["passes"]
                and all(controls["result"]["power"][k][f]["passes"] for f in plan5["decision"]["required_families"])]
        ran6 = [s for s in B.STRENGTHS if gate6[s]["passes"]]
        if ran5 != [k for k in K.KINDS if first5["kinds"][k]["verdict"] != "UNTESTABLE_AT_THIS_LENGTH"] or \
                ran6 != [s for s in B.STRENGTHS if first6["kinds"][s]["outcome"] != "UNTESTABLE_AT_THIS_LENGTH"]:
            raise RuntimeError("what may be run is not what was run the first time")
        out5 = {k: {"verdict": "UNTESTABLE_AT_THIS_LENGTH"} for k in K.KINDS if k not in ran5}
        for k in ran5:
            R.permit(k, "CONFIRMATORY", plan5)
            rows = Parallel(cfg["workers"])(delayed(T.reading)(k, i, [args.seed]) for i in range(n))
            R.hold(f"phase8/{k}.json", {"rows": rows})
            out5[k] = R.summary([r["score"] for r in rows], scores[k], controls["result"]["power"][k], first5["level"], plan5)
        R.permit("abbreviated_english", "EXPLORATORY", plan5)
        out6, held = {s: {"outcome": "UNTESTABLE_AT_THIS_LENGTH"} for s in B.STRENGTHS if s not in ran6}, False
        for s in ran6:
            rows = Parallel(cfg["workers"])(delayed(P6.reading)(s, i, cfg["seeds"]["p6"]) for i in range(len(B.setup()[4])))
            out6[s] = B.summary(rows, first6["level"])
            held |= out6[s]["readings_passing"] > 0
        run.result.update({"phase5": out5, "phase6": out6})
    held |= any(v["verdict"] == "STATISTICALLY_SUPPORTED" or v.pop("hold_back", False) for v in list(out5.values()))
    base = {"timestamp": now_iso(), "phase": "8", "cipher": "both", "transcription_variant": "all_readings", "corpus": "Brown",
            "git_commit": run.meta["git"]["commit"], "status": "complete", "result_file": "results/phase8/repeat.json"}
    rows = [{**base, "trial_id": f"P5-{k}-R8", "method": f"simple_cipher_{k}", "seed": str(args.seed),
             "parameters_hash": f"{config_hash(plan5)[:16]}:{k}"} for k in ran5] + \
           [{**base, "trial_id": f"P6-{s}-R8", "method": f"exploratory_abbreviated_{s}", "seed": str(cfg["seeds"]["p6"]),
             "parameters_hash": f"{config_hash(plan6)[:16]}:{s}"} for s in ran6]
    if held:
        R.hold("phase8/held_ledger_rows.json", {"rows": rows})
        print("HELD: tell the principal investigator now. Nothing public was written. Do not commit, push or continue.")
        return
    again5, again6 = R.public({"kinds": out5, "level": first5["level"]}), B.public({"kinds": out6, "level": first6["level"]})
    result = {"phase5": again5, "phase6": again6, "comparison": compare(first5["kinds"], again5["kinds"], first6["kinds"], again6["kinds"])}
    PUBLIC.parent.mkdir(parents=True, exist_ok=True)
    PUBLIC.write_text(json.dumps({"meta": run.meta, "config": cfg, "result": result}, indent=2) + "\n")
    ledger.append(rows)
    print("Done. Public statistics are in results/phase8/repeat.json; readings stay in private/.")


if __name__ == "__main__":
    main()
