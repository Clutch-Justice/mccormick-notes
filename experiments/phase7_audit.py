"""Phase 7: count the register, and two mechanical checks. No proposed method is run on the notes and no reading is produced.

1. Hidden-letter rules (P7-10): how many common English words share each written form. Uses English only, not the notes.
   Also whether the author's own alternative words for one group all fit the stated rules (quoted input is private).
2. Quoted extracts (P7-31): whether they occur in the frozen transcriptions. Counts only.
"""
import csv
import json
import re
import statistics as st
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mccormick import families as F, phase2 as P2  # noqa: E402
from mccormick.guard import private_path, refuse_on_ci  # noqa: E402
from mccormick.runmeta import ROOT, Run, load_config, parse_args  # noqa: E402

CLASSES = ("INVALID", "VALID BUT NONUNIQUE", "POTENTIALLY SUPPORTED", "NOT ASSESSED")


def hidden_forms(word: str) -> set[str]:
    """Write every second letter, from the first or second; end in E if the last letter shows, SE if the one before it does."""
    out = set()
    for start in (0, 1):
        seen = range(start, len(word), 2)
        if len(seen):
            out.add(word[start::2] + ("E" if seen[-1] == len(word) - 1 else "SE"))
    return out


def words_per_form(words) -> dict:
    by = defaultdict(set)
    for w in words:
        for f in hidden_forms(w):
            by[f].add(w)
    n = [min(len(by[f]) for f in hidden_forms(w)) for w in words]  # the writer's better choice of form
    return {"words": len(n), "median_words_per_form": st.median(n), "share_ambiguous": sum(x > 1 for x in n) / len(n),
            "most_words_for_one_form": max(map(len, by.values()))}


def main() -> None:
    refuse_on_ci("the Phase 7 audit")
    args = parse_args()
    cfg = load_config(args.config)
    rows = list(csv.DictReader(open(ROOT / cfg["register"])))
    if any(r["plaintext"] != "not recorded" or r["classification"] not in CLASSES for r in rows):
        raise RuntimeError("the register holds a reading or an unknown class")
    if any(r["classification"] == "POTENTIALLY SUPPORTED" for r in rows):
        raise RuntimeError("HELD: tell the principal investigator")
    quoted = json.loads(private_path(cfg["private_inputs"]).read_text())
    plan2 = P2.load_plan()
    with Run(cfg["experiment"], args, cfg) as run:
        cl, rs = Counter(r["classification"] for r in rows), Counter(r["reason"] for r in rows)
        corpus = Counter(w for ws in F.brown_words(plan2["corpus"]["file"], plan2["corpus"]["sha256"]).values() for w in ws)
        words = sorted(w for w, k in corpus.items() if k >= cfg["min_word_count"] and len(w) >= cfg["min_word_length"])
        given = [(g, w) for g, ws in quoted["P7-10"].items() for w in ws]
        reads = [[re.sub(r"\W", "", s) for _, s in lines] for _, lines in P2.readings(plan2)]
        ext = [re.sub(r"\W", "", x) for x in quoted["P7-31"]]
        run.result.update({
            "entries": len(rows), "system_claims": sum(1 for _ in csv.DictReader(open(ROOT / cfg["system_register"]))),
            "classes": {c.replace(" ", "_"): cl[c] for c in CLASSES}, "reasons": dict(rs),
            "links_withheld": sum("withheld" in r["source_url"] for r in rows),
            "hidden_letters": {**words_per_form(words), "groups_with_author_alternatives": len(quoted["P7-10"]),
                               "author_alternatives": len(given), "alternatives_that_fit": sum(g in hidden_forms(w) for g, w in given)},
            "extracts": {"quoted": len(ext), "readings": len(reads),
                         "found_in_any_reading": sum(any(x in ln for r in reads for ln in r) for x in ext)}})


if __name__ == "__main__":
    main()
