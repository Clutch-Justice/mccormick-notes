"""Phase 3: information limits per hypothesis family (configs/phase3/plan.yaml).

Uses English text and simple counts from the frozen transcriptions. Never scores or tries to read the notes."""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

import numpy as np
from joblib import Parallel, delayed

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mccormick import families as F, limits as M, phase2 as P  # noqa: E402
from mccormick.runmeta import ROOT, Run, load_config, parse_args  # noqa: E402

_STATE = {}


def notes_counts(p2):
    share = json.loads((ROOT / "results/phase1/transcriptions.json").read_text())["result"]["disputed_share"]
    out = {}
    for v in p2["readings"]["frozen"]:
        lines = json.loads((ROOT / f"transcriptions/{v}.json").read_text())["lines"]
        seq = "".join(x["sequence"] for x in lines)
        letters = re.findall("[A-Z]", seq)
        groups = [g for x in lines for g in re.findall("[A-Z0-9]+", x["text"])]
        out[v] = {"letters": len(letters), "usable_letters": len(letters) * (1 - share),
                  "distinct_symbols": len(set(re.findall("[A-Z0-9]", seq))), "groups": len(groups),
                  "distinct_groups": len(set(groups))}
    return out


def corpora(p2):
    words = F.brown_words(p2["corpus"]["file"], p2["corpus"]["sha256"])
    return words, F.files("decoy", words), F.files("positive", words)


def letter_task(p2, strength, order):
    _, train, held = corpora(p2)
    get = lambda f: np.concatenate(F.forms(p2["corpus"]["file"], p2["corpus"]["sha256"], f, strength))  # noqa: E731
    m = M.LetterModel(np.concatenate([get(f) for f in train]), order)
    return strength, [m.bits(get(f)) for f in held]


def abbreviation_task(p2, seed, strength, idx, n_letters):
    words, train, held = corpora(p2)
    if "model" not in _STATE:
        _STATE["model"] = M.WordModel([words[f] for f in train], extra=[w for f in held for w in words[f]])
    model = _STATE["model"]
    cands = _STATE.setdefault(strength, None) or M.Candidates(model, strength)
    _STATE[strength] = cands
    order = np.random.default_rng([seed, 1]).permutation(len(held))
    out = []
    for i in idx:
        rng = np.random.default_rng([seed, 2, i])
        text = words[held[order[i]]]
        s = int(rng.integers(len(text)))
        pick, total = [], 0
        for w in text[s:] + text[:s]:
            f = F.abbreviate(w, strength, rng)
            if f:
                pick.append((w, f))
                total += len(f)
                if total >= n_letters:
                    break
        row = {"passage": i, "words": len(pick)}
        for setting in ("running", "list"):
            use = pick if setting == "running" else [pick[j] for j in rng.permutation(len(pick))]
            for part, k in (("full", len(use)), ("half", len(use) // 2)):
                r = M.posterior(model, [cands.get(f) for _, f in use[:k]], setting == "running")
                row[f"{setting}_{part}_bits"] = r["bits"]
                if part == "full":
                    row[f"{setting}_words_right"] = float(np.mean([model.words[b] == w for b, (w, _) in zip(r["best"], use)]))
        out.append(row)
    return strength, out


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    p2 = P.load_plan()
    F.ensure_corpus(p2)
    if args.seed != cfg["seed"]:
        raise SystemExit("use the plan's seed")
    workers = min(cfg["workers"], 3)
    with Run("phase3_limits", args, cfg) as run:
        boot = lambda v: M.bootstrap(v, np.random.default_rng([args.seed, 9]))  # noqa: E731
        notes = notes_counts(p2)
        usable = min(v["usable_letters"] for v in notes.values())
        symbols = max(v["distinct_symbols"] for v in notes.values())
        letters = round(np.mean([v["letters"] for v in notes.values()]))
        fewest_groups = min(v["groups"] for v in notes.values())
        run.result["notes"] = {"by_reading": notes, "usable_letters": usable, "distinct_symbols": symbols,
                               "letters_mean": letters, "fewest_groups": fewest_groups}

        # letter ciphers
        lc = cfg["letter_ciphers"]
        bits = dict(Parallel(n_jobs=workers)(delayed(letter_task)(p2, s, lc["letter_model_order"]) for s in lc["plaintexts"]))
        w = lc["columns"]
        keys = {"one_to_one": M.log2_factorial(26), "homophonic": symbols * math.log2(26),
                "one_to_one_plus_columns": M.log2_factorial(26) + M.log2_factorial(w)}
        text, red = {}, {}
        for s, v in bits.items():
            b = boot(v)
            red[s] = math.log2(26) - b["ci95"][1]
            text[s] = {"bits_per_letter": b, "redundancy_cautious": red[s]}
        ciphers = {}
        for k, key in keys.items():
            need = {s: key / red[s] for s in red}
            ciphers[k] = {"key_bits": key, "needed_letters": need, "worst_needed": max(need.values()),
                          "ratio": usable / max(need.values()), "verdict": M.by_length(usable, max(need.values()))}
        n = letters
        ciphers["any_order"] = {"key_bits": M.log2_factorial(n), "key_bits_per_letter": M.log2_factorial(n) / n,
                                "best_redundancy": max(red.values()),
                                "verdict": M.by_length(usable, None if M.log2_factorial(n) / n > max(red.values()) else 1)}
        run.result["letter_ciphers"] = {"text": text, "ciphers": ciphers}

        # codebook, and shorthand with arbitrary personal forms
        words, train, held = corpora(p2)
        rng = np.random.default_rng([args.seed, 3])
        book = {}
        for V in cfg["codebook"]["vocabulary"]:
            m = M.WordModel([words[f] for f in train], top=V)
            toks = np.array([m.id[x] for i in rng.permutation(len(held)) for x in words[held[i]] if x in m.id])
            toks = toks[:cfg["codebook"]["max_groups"]]
            for setting in cfg["codebook"]["settings"]:
                h = boot([m.bits(words[f], setting == "running") for f in held])
                t = toks if setting == "running" else rng.permutation(toks)
                first = np.zeros(len(t), int)
                first[np.unique(t, return_index=True)[1]] = 1
                types = np.cumsum(first)
                need = M.codebook_needed(types, V, h["ci95"][1])
                gain = math.log2(V) - h["ci95"][1]
                book[f"{setting}_{V}"] = {
                    "bits_per_word": h, "needed_groups": need, "searched_up_to": len(t),
                    "verdict": M.by_length(fewest_groups, need),
                    "surplus_bits_with_the_notes_own_repeats": {
                        r: v["groups"] * gain - v["distinct_groups"] * math.log2(V) for r, v in notes.items()}}
        run.result["codebook"] = book

        # abbreviation
        ab = cfg["abbreviation"]
        tasks = [(s, range(a, min(a + 10, ab["passages"]))) for s in ab["strengths"] for a in range(0, ab["passages"], 10)]
        done = Parallel(n_jobs=workers)(delayed(abbreviation_task)(p2, args.seed, s, i, letters) for s, i in tasks)
        abbr = {}
        for s in ab["strengths"]:
            rows = [r for k, out in done if k == s for r in out]
            for setting in ab["settings"]:
                full, half = boot([r[f"{setting}_full_bits"] for r in rows]), boot([r[f"{setting}_half_bits"] for r in rows])
                grows = full["ci95"][0] > 1 and full["mean"] > half["mean"]
                abbr[f"{s}_{setting}"] = {
                    "words": boot([r["words"] for r in rows]), "residual_bits": full, "residual_bits_half": half,
                    "bits_per_word": full["mean"] / float(np.mean([r["words"] for r in rows])),
                    "words_right": boot([r[f"{setting}_words_right"] for r in rows]),
                    "verdict": "NO_LENGTH_IS_ENOUGH" if grows else "ENOUGH_IN_PRINCIPLE"}
        run.result["abbreviation"] = abbr

        pick = lambda d, s: [v["verdict"] for k, v in d.items() if s in k]      # noqa: E731
        h1 = {**{k: v["verdict"] for k, v in ciphers.items()},
              "codebook": M.worst([v["verdict"] for v in book.values()])}
        h2 = {"rule_known": M.worst(pick(abbr, "running")), "arbitrary_forms": M.worst(pick(book, "running"))}
        h3 = {"rule_known": M.worst(pick(abbr, "list")), "arbitrary_forms": M.worst(pick(book, "list"))}
        run.result["verdicts"] = {"H1": h1, "H2": h2, "H3": h3,
                                  "H4": M.worst([*h1.values(), *h2.values(), *h3.values()]), "H5": "NO_READING_TO_FIND"}


if __name__ == "__main__":
    main()
