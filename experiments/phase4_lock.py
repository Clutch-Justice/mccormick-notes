"""Lock the preregistration: hash every file it depends on, once the solver gate has a clean result.

With --amend "Amendment N": renew the lock for an amendment already written in PREREGISTRATION.md. Refused once the
notes have been run."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mccormick.prereg import LOCK, PLAN  # noqa: E402
from mccormick.runmeta import ROOT, git_commit, load_config, now_iso, sha256_file  # noqa: E402


def main():
    amend = sys.argv[2] if len(sys.argv) == 3 and sys.argv[1] == "--amend" else None
    old = json.loads(LOCK.read_text()) if LOCK.exists() else None
    if old and not amend:
        raise SystemExit("already locked; changes need a dated amendment and --amend")
    if amend:
        if not old or f"### {amend}, " not in (ROOT / "PREREGISTRATION.md").read_text() or \
                amend in [a["name"] for a in old["amendments"]]:
            raise SystemExit("write the amendment in PREREGISTRATION.md first; each is locked once")
        if (ROOT / "results/phase5/confirmatory.json").exists() or (ROOT / "private/phase5").exists():
            raise SystemExit("the notes have been run; nothing may change")
    git = git_commit()
    if git["dirty"]:
        raise SystemExit("commit everything first")
    plan = load_config(PLAN)
    d = json.loads((ROOT / "results/phase4/solver_gate.json").read_text())
    if d["meta"]["status"] != "complete" or d["meta"]["git"]["dirty"]:
        raise SystemExit("the solver gate is not clean and complete")
    cfg = load_config(ROOT / "configs/phase4/solver.yaml")
    if d["config"] != json.loads(json.dumps(cfg)):
        raise SystemExit("the solver gate was run with other settings")
    new = {f: sha256_file(ROOT / f) for f in plan["locked_files"]}
    if amend:
        changed = sorted(f for f in new if new[f] != old["sha256"].get(f))
        old["amendments"].append({"name": amend, "locked_utc": now_iso(), "parent_commit": git["commit"],
                                  "changed": {f: {"before": old["sha256"].get(f), "after": new[f]} for f in changed}})
        old["sha256"] = new
        LOCK.write_text(json.dumps(old, indent=1) + "\n")
        print("renewed for", amend, "changed:", *changed)
        return
    LOCK.write_text(json.dumps({"locked_utc": now_iso(), "parent_commit": git["commit"],
                                "solver_gate_passed": {k: v["passes"] for k, v in d["result"]["kinds"].items()},
                                "sha256": new,
                                "amendments": []}, indent=1) + "\n")
    print("locked", len(plan["locked_files"]), "files")


if __name__ == "__main__":
    main()
