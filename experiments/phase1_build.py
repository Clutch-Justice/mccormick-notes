"""Build the frozen transcription variants, the disagreement log and layout data. Records shapes, not meaning."""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mccormick import transcription as T  # noqa: E402
from mccormick.runmeta import ROOT, Run, load_config, parse_args, sha256_file  # noqa: E402


def reconcile(proj, others, rows, adj):
    """Cells with merged options; returns (variant, accepted cells)."""
    accept = {a["cell"]: a["add"] for a in adj["accept"]}
    votes = {}
    for name, var in others.items():
        for lid, cells in proj.items():
            if lid in var:
                for idx, text in T.align(cells, var[lid]):
                    if idx is not None:
                        votes.setdefault(f"{lid}:{idx + 1}", []).append(text)
    out = {}
    for lid, cells in proj.items():
        out[lid] = []
        for i, c in enumerate(cells, 1):
            key = f"{lid}:{i}"
            opts = c["options"] + [x for x in accept.get(key, []) if x not in c["options"]]
            n = Counter(v for v in [c["options"][0], *votes.get(key, [])] if v in opts)
            top = max(n.values())
            first = c["options"][0] if n[c["options"][0]] == top else next(o for o in opts if n[o] == top)
            out[lid].append({"options": [first] + [o for o in opts if o != first], "gap_before": c["gap_before"]})
    return out


def document(name, var, source, hashes):
    lines = []
    for lid, cells in var.items():
        lines.append({"line": lid, "page": int(lid[1]), "text": T.primary(cells, gaps=True), "sequence": T.primary(cells),
                      "cells": [{"id": f"{lid}:{i}", **c} for i, c in enumerate(cells, 1)]})
    return {"variant": name, "source": source, "inputs": hashes, "lines": lines}


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    adj, layout = load_config(ROOT / cfg["adjudication"]), load_config(ROOT / cfg["layout"])
    with Run("phase1_build", args, cfg) as run:
        raw = {k: T.load_raw(ROOT / v["raw"]) for k, v in cfg["variants"].items()}
        proj, others = raw["project"], {k: v for k, v in raw.items() if k != "project"}
        rows = [r for k, v in others.items() for r in T.compare(proj, v, k)]
        verdict = {a["cell"]: ("accepted", a["why"]) for a in adj["accept"]}
        verdict.update({a["cell"]: ("rejected", a["why"]) for a in adj["reject"]})
        known = set()
        for r in rows:
            if r["kind"] == "within_options":
                r["verdict"], r["reason"] = "already an option", ""
            elif r["kind"] == "line_missing":
                r["verdict"], r["reason"] = "line absent from source", ""
            else:
                r["verdict"], r["reason"] = verdict[r["cell"]]      # KeyError = a disagreement nobody looked at
                known.add(r["cell"])
        if set(verdict) - known:
            raise RuntimeError(f"adjudication for cells with no disagreement: {sorted(set(verdict) - known)}")
        rec = reconcile(proj, others, rows, adj)
        with open(ROOT / cfg["disagreements"], "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)

        docs = {k: document(k, raw[k], v["source"], {v["raw"]: sha256_file(ROOT / v["raw"])})
                for k, v in cfg["variants"].items()}
        docs["reconciled"] = document("reconciled", rec, cfg["reconciliation_rule"].strip(), {
            **{v["raw"]: sha256_file(ROOT / v["raw"]) for v in cfg["variants"].values()},
            cfg["adjudication"]: sha256_file(ROOT / cfg["adjudication"])})
        frozen = {}
        for k, d in docs.items():
            p = ROOT / "transcriptions" / f"{k}.json"
            p.write_text(json.dumps(d, indent=1, ensure_ascii=False) + "\n")
            frozen[f"transcriptions/{k}.json"] = sha256_file(p)

        text = {lid: T.primary(c, gaps=True) for lid, c in rec.items()}
        lay = {**layout, "computed_from": "reconciled variant, first readings", "lines": {
            lid: {"parenthesised_groups": re.findall(r"\([^()]*\)", t), "numerals": re.findall(r"\d+(?:[./]\d+)*", t),
                  "fractions": re.findall(r"\d+/\d+", t), "dashes": t.count("-"), "gaps": t.count(" "),
                  "characters": len(rec[lid])} for lid, t in text.items()}}
        (ROOT / "transcriptions/layout.json").write_text(json.dumps(lay, indent=1) + "\n")
        frozen["transcriptions/layout.json"] = sha256_file(ROOT / "transcriptions/layout.json")
        frozen[cfg["disagreements"]] = sha256_file(ROOT / cfg["disagreements"])
        (ROOT / cfg["frozen"]).write_text(json.dumps({"frozen": "2026-12-22", "rule": "Changes only by dated amendment",
                                                       "sha256": frozen}, indent=1) + "\n")

        cells = [(f"{lid}:{i}", c) for lid, cs in rec.items() for i, c in enumerate(cs, 1)]
        disputed = [k for k, c in cells if len(c["options"]) > 1]
        firsts = {f"{lid}:{i}": c["options"][0] for lid, cs in proj.items() for i, c in enumerate(cs, 1)}
        run.result.update({
            "cells": len(cells), "cells_by_page": {f"page{p}": sum(k[1] == str(p) for k, _ in cells) for p in (1, 2)},
            "lines_by_page": {f"page{p}": sum(x[1] == str(p) for x in rec) for p in (1, 2)},
            "disputed": len(disputed), "disputed_share": len(disputed) / len(cells),
            "disputed_by_page": {f"page{p}": sum(k[1] == str(p) for k in disputed) for p in (1, 2)},
            "uncertain_in_project_reading": sum(len(c["options"]) > 1 for cs in proj.values() for c in cs),
            "disagreements_by_source": dict(Counter(r["variant"] for r in rows)),
            "verdicts": dict(Counter(r["verdict"] for r in rows)),
            "accepted_cells": len(adj["accept"]), "rejected_cells": len(adj["reject"]),
            "first_readings_changed_by_reconciliation": [k for k, c in cells if firsts[k] != c["options"][0]],
            "distinct_characters": len(set("".join(c["options"][0] for _, c in cells))),
            "enclosed_regions_page2": len(layout["page2"]["enclosed_regions"]), "frozen_files": len(frozen)})


if __name__ == "__main__":
    main()
