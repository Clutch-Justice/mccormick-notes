"""Copy the pinned Project Zodiac files verbatim into vendor/project_zodiac/ and write MANIFEST.json.

Usage: python tools/vendor_zodiac.py /path/to/clone/of/project-zodiac
The manifest records, per file, the sha256 and the git blob id at the pinned commit, so anyone can check the copies
against the public repository. Vendored files are never edited; adaptations live in src/mccormick/.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

REPO = "https://github.com/Clutch-Justice/project-zodiac"
COMMIT = "38ce2c36910bd6b16fe0e21642e538af76e5bad2"
PATHS = ["LICENSE", "Makefile", "requirements.txt", "src/zodiac", "tests", "configs/prereg",
         ".github/workflows/amend4-power.yml", "experiments/amend4_step2.py", "experiments/amend4_power_intervals.py",
         "experiments/phase5_actions_plan.py", "experiments/ci_prepare_inputs.py", "experiments/env_record.py",
         "experiments/phase9_report.py", "experiments/phase5_targets.py"]
EXCLUDE = {"tests/test_transcriptions.py": "tests Zodiac transcription data that is not vendored"}
DEST = Path(__file__).resolve().parents[1] / "vendor" / "project_zodiac"


def main(clone: str) -> None:
    def git(*a: str) -> bytes:
        return subprocess.run(["git", "-C", clone, *a], check=True, capture_output=True).stdout

    files = []
    for line in git("ls-tree", "-r", COMMIT, "--", *PATHS).decode().splitlines():
        info, path = line.split("\t", 1)
        if path in EXCLUDE:
            continue
        blob = info.split()[2]
        data = git("cat-file", "blob", blob)
        out = DEST / path
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
        files.append({"path": path, "sha256": hashlib.sha256(data).hexdigest(), "git_blob": blob})
    (DEST / "MANIFEST.json").write_text(json.dumps(
        {"repository": REPO, "commit": COMMIT, "license": "MIT", "excluded": EXCLUDE, "files": files}, indent=1) + "\n")
    print(f"{len(files)} files vendored")


if __name__ == "__main__":
    main(sys.argv[1])
