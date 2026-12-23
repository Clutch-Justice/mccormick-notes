"""Phase 4 lock, permission checks for target runs, and the release filter for anything learned from the notes."""
from __future__ import annotations

import json
import subprocess
from typing import Dict

from .guard import private_path, refuse_on_ci
from .runmeta import ROOT, load_config, sha256_file

LOCK = ROOT / "configs/phase5/LOCK.json"
PLAN = ROOT / "configs/phase5/plan.yaml"
STATUS = ("CONFIRMATORY", "EXPLORATORY", "UNTESTABLE_DO_NOT_RUN")
VERDICTS = ("UNTESTABLE_AT_THIS_LENGTH", "NOT_SUPPORTED", "INCONCLUSIVE", "HELD_FOR_PRINCIPAL_INVESTIGATOR")


class NotPermitted(RuntimeError):
    pass


def check_lock(lock=None) -> Dict:
    """Every locked file must be byte-for-byte what was locked, or covered by a dated amendment in the lock."""
    if lock is None:
        if not LOCK.exists():
            raise NotPermitted("the preregistration is not locked")
        if subprocess.run(["git", "diff", "--quiet", "HEAD", "--", str(LOCK)], cwd=ROOT).returncode or \
                subprocess.run(["git", "ls-files", "--error-unmatch", str(LOCK)], cwd=ROOT, capture_output=True).returncode:
            raise NotPermitted("the lock is not committed")
        lock = json.loads(LOCK.read_text())
    changed = [f for f, h in lock["sha256"].items() if not (ROOT / f).exists() or sha256_file(ROOT / f) != h]
    if changed:
        raise NotPermitted(f"changed since the lock: {changed}; write a dated amendment and lock again")
    return lock


def permit(test: str, stage: str, plan: Dict | None = None) -> None:
    """stage: CONFIRMATORY or EXPLORATORY. Anything not listed for that stage is refused."""
    refuse_on_ci("a run on the notes")
    plan = plan or load_config(PLAN)
    status = plan["tests"].get(test, {}).get("status")
    if status != stage:
        raise NotPermitted(f"{test}: preregistered as {status or 'not listed'}, not {stage}")


def public(x, path: str = "result"):
    """Pass numbers, true/false and fixed verdict words only. Free text raises: it could carry a reading."""
    if x is None or isinstance(x, (bool, int, float)) or (isinstance(x, str) and x in VERDICTS):
        return x
    if isinstance(x, dict):
        bad = [k for k in x if not (isinstance(k, str) and k.replace("_", "").isalnum() and k in PUBLIC_KEYS)]
        if bad:
            raise NotPermitted(f"{path}: {len(bad)} key(s) not on the public list")
        return {k: public(v, f"{path}.{k}") for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [public(v, path) for v in x]
    raise NotPermitted(f"{path}: a {type(x).__name__} may not be made public")


PUBLIC_KEYS = {"one_to_one", "homophonic", "columns", "verdict", "readings", "readings_beating_all_decoys", "score_min",
               "score_max", "p_max", "decoys", "level", "C2", "C3", "C4_light_running", "C4_light_list",
               "C4_skeleton_running", "C4_skeleton_list", "C4_strong_running", "C4_strong_list", "kinds"}


def hold(rel: str, payload: Dict) -> None:
    """Everything that contains or could rebuild a reading goes to private/ and nowhere else."""
    private_path(rel).write_text(json.dumps(payload, indent=1) + "\n")
