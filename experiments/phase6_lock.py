"""Lock Phase 6 once the principal investigator has approved amendment 2. PREREGISTRATION.md and every other file under
the Phase 5 lock must be unchanged; this adds a second lock beside it and never renews the first."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mccormick.abbrev import LOCK6, PLAN6  # noqa: E402
from mccormick.prereg import check_lock  # noqa: E402
from mccormick.runmeta import ROOT, git_commit, load_config, now_iso, sha256_file  # noqa: E402

if __name__ == "__main__":
    old = check_lock()
    git = git_commit()
    if LOCK6.exists() or git["dirty"]:
        raise SystemExit("already locked, or something is not committed")
    files = load_config(PLAN6)["locked_files"] + list(old["sha256"])
    if not (ROOT / files[0]).exists():
        raise SystemExit("amendment 2 has not been approved: AMENDMENT_2.md does not exist")
    LOCK6.write_text(json.dumps({"locked_utc": now_iso(), "parent_commit": git["commit"],
                                 "sha256": {f: sha256_file(ROOT / f) for f in files}}, indent=1) + "\n")
    print("locked", len(files), "files")
