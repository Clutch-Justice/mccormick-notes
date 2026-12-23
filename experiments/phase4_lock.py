"""Lock the preregistration: hash every file it depends on, once the solver gate has a clean result."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mccormick.prereg import LOCK, PLAN  # noqa: E402
from mccormick.runmeta import ROOT, git_commit, load_config, now_iso, sha256_file  # noqa: E402


def main():
    if LOCK.exists():
        raise SystemExit("already locked; changes need a dated amendment in PREREGISTRATION.md and this file's `amendments`")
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
    LOCK.write_text(json.dumps({"locked_utc": now_iso(), "parent_commit": git["commit"],
                                "solver_gate_passed": {k: v["passes"] for k, v in d["result"]["kinds"].items()},
                                "sha256": {f: sha256_file(ROOT / f) for f in plan["locked_files"]},
                                "amendments": []}, indent=1) + "\n")
    print("locked", len(plan["locked_files"]), "files")


if __name__ == "__main__":
    main()
