"""Check vendored files against their manifest (sha256 and git blob id), and that no file was added or removed."""
from __future__ import annotations

import hashlib
import json
from typing import Dict

from . import VENDOR


def verify() -> Dict:
    m = json.loads((VENDOR / "MANIFEST.json").read_text())
    problems = []
    for f in m["files"]:
        p = VENDOR / f["path"]
        if not p.exists():
            problems.append(f"missing {f['path']}")
            continue
        data = p.read_bytes()
        blob = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
        if hashlib.sha256(data).hexdigest() != f["sha256"] or blob != f["git_blob"]:
            problems.append(f"changed {f['path']}")
    present = {str(p.relative_to(VENDOR)) for p in VENDOR.rglob("*")
               if p.is_file() and "__pycache__" not in p.parts and p.name != ".DS_Store"}
    extra = present - {f["path"] for f in m["files"]} - {"MANIFEST.json"}
    problems += [f"unlisted {x}" for x in sorted(extra)]
    return {"repository": m["repository"], "commit": m["commit"], "files": len(m["files"]), "problems": problems}
