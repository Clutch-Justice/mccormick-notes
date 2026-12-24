"""Phase 8: recompute what the reviewers' main findings rest on. Public results and made-up ciphers only."""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mccormick import cipher as K, confirm as T  # noqa: E402
from mccormick.intervals import clopper_pearson  # noqa: E402
from mccormick.runmeta import ROOT, Run, load_config, parse_args  # noqa: E402


def load(p):
    return json.loads((ROOT / "results" / p).read_text())


def rate(k, n):
    return {"count": k, "of": n, "share": k / n, "ci95": list(clopper_pearson(k, n, 0.95))}


def texture(kind, genre, seed):
    """Repetition and character entropy of the Phase 5 known answers, rebuilt from their seeds without solving them."""
    cfg, plan2, _, layouts = T.setup()
    rep, ent = [], []
    for i, f in enumerate(T.gate_files()):
        rng = np.random.default_rng([seed, 2, 0, K.KINDS.index(kind), T.GENRES.index(genre), i])
        L = layouts[int(rng.integers(len(layouts)))]
        y = K.known_answer(kind, L, plan2, cfg["solver"], genre, f, cfg["known_answers"]["misread"], rng)[0]
        full = L.code.copy()
        full[slice(None) if kind == "homophonic" else full < 26] = y
        rep.append(K.repeat_share(full, L))
        c = np.bincount(full)
        c = c[c > 0] / len(full)
        ent.append(float(-(c * np.log2(c)).sum()))
    return np.array(rep), np.array(ent)


def main():
    args = parse_args()
    cfg = load_config(args.config)
    with Run(cfg["experiment"], args, cfg) as run:
        notes = load("phase5/confirmatory.json")["result"]
        lev, scores = notes["level"], load("phase5/controls/scores_rest.json")
        p2 = load("phase2/comparison.json")["result"]
        lo, hi = p2["measures"]["R3"]["min"], p2["measures"]["R3"]["max"]
        kinds = {}
        for k in K.KINDS:
            fam = {f: np.array(v) for f, v in scores[k].items() if f != "answers"}
            ans = [r for r in scores[k]["answers"] if r["misread"]]
            top = notes["kinds"][k]["score_max"]
            low = [r for r in ans if r["score"] <= top]
            by = {g: [r["score"] for r in ans if r["genre"] == g] for g in T.GENRES}
            reach = {f: d for f, d in fam.items() if 1 / (len(d) + 1) < lev}      # families where a pass was possible at all
            joint = [all(T.p_high(r["score"], d) < lev for d in reach.values()) for r in ans]
            kinds[k] = {"best_reading_p": {f: T.p_high(top, fam[f]) for f in ("C2", "C3")},
                        "best_reading_beats_both_shuffles": all(T.p_high(top, fam[f]) < lev for f in ("C2", "C3")),
                        "smallest_possible_p": {f: 1 / (len(d) + 1) for f, d in fam.items()},
                        "families_where_a_pass_was_possible": len(reach),
                        "true_ciphers_as_low": len(low), "of_these_search_missed_the_answer": sum(not r["ge_truth"] for r in low),
                        "beats_all_reachable_families_at_once": rate(sum(joint), len(joint)),
                        "most_as_low_that_still_rejects": max(j for j in range(9) if (1 + j) / (len(by["list"]) + 1) <= 0.01)}
            if k != "columns":                         # reordering changes repetition by design
                t = {g: texture(k, g, cfg["phase5_control_seed"]) for g in T.GENRES}
                kinds[k]["repeats"] = {g: {"min": float(r.min()), "median": float(np.median(r)), "max": float(r.max()),
                                           "inside_notes_range": int(((r >= lo) & (r <= hi)).sum()), "of": len(r)} for g, (r, _) in t.items()}
                kinds[k]["lowest_entropy"] = float(min(e.min() for _, e in t.values()))
        a = p2["families"]["C4_strong_list"]
        n2 = round(1 / a["p_min"]) - 1
        run.result.update({"kinds": kinds, "notes_repeats": [lo, hi], "notes_entropy": [p2["measures"]["H1"][e] for e in ("min", "max")],
                           "strong_list": {"decoys": n2, "most_decoys_beyond_the_notes": round(a["p_max"] * (n2 + 1)) - 1,
                                           "allowed": int(p2["alpha_corrected"] * (n2 + 1)) - 1,
                                           "readings_at_most": a["readings"] - a["readings_below_alpha"]},
                           "disputed_share": load("phase1/transcriptions.json")["result"]["disputed_share"]})


if __name__ == "__main__":
    main()
