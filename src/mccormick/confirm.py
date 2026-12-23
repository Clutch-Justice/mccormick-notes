"""The simple-letter-cipher test: units of work, p-values, power gate and verdict (configs/phase5/plan.yaml)."""
from __future__ import annotations

import functools
from typing import Dict, List, Sequence

import numpy as np

from . import cipher as K, families as F, phase2 as P, solver as S
from .intervals import clopper_pearson
from .runmeta import ROOT, load_config

SOLVER = ROOT / "configs/phase4/solver.yaml"
PLAN = ROOT / "configs/phase5/plan.yaml"
GENRES = ["running", "list"]


@functools.lru_cache(maxsize=1)
def setup():
    """(solver config, corpus plan, words by file, layouts of the 104 readings)."""
    plan2 = P.load_plan()
    F.ensure_corpus(plan2)
    words = F.brown_words(plan2["corpus"]["file"], plan2["corpus"]["sha256"])
    return load_config(SOLVER), plan2, words, [P.layout(lines) for _, lines in P.readings(plan2)]


@functools.lru_cache(maxsize=1)
def model() -> S.IntLM:
    cfg, _, words, _ = setup()
    return S.IntLM(["".join(words[f]) for f in K.pool("model", words, cfg)], cfg["language_model"]["order"])


def gate_files() -> List[str]:
    cfg, _, words, _ = setup()
    return K.pool("gate", words, cfg)


def known_answer(kind: str, genre: str, i: int, misread: bool, seed: Sequence[int]) -> Dict:
    """Solve known answer number i (file i of the gate files)."""
    cfg, plan2, _, layouts = setup()
    rng = np.random.default_rng([*seed, K.KINDS.index(kind), GENRES.index(genre), i])
    L = layouts[int(rng.integers(len(layouts)))]
    y, runs, page, pruns, truth = K.known_answer(kind, L, plan2, cfg["solver"], genre, gate_files()[i],
                                                 cfg["known_answers"]["misread"] if misread else 0, rng)
    r, t = S.solve(kind, y, runs, page, model(), rng, cfg["solver"]), model().score(truth, pruns)
    return {"i": i, "misread": misread, "score": r["score"] / len(y), "truth": t / len(y), "ge_truth": bool(r["score"] >= t),
            "letters_correct": float((r["plain"] == truth).mean())}


def decoy(kind: str, name: str, i: int, seed: Sequence[int]) -> float:
    cfg, plan2, _, layouts = setup()
    rng = np.random.default_rng([*seed, K.KINDS.index(kind), K.DECOYS.index(name), i])
    L = layouts[int(rng.integers(len(layouts)))]
    _, runs, page = K.view(kind, L)
    x = K.decoy(name, kind, L, plan2, {**cfg["solver"], "file_roles": cfg["file_roles"],
                                       "amendment_1": load_config(PLAN)["amendment_1"]}, rng)
    return S.solve(kind, x, runs, page, model(), rng, cfg["solver"])["score"] / len(x)


def reading(kind: str, i: int, seed: Sequence[int]) -> Dict:
    """Solve reading i of the notes. Called only by experiments/target_phase5_confirm.py."""
    cfg, _, _, layouts = setup()
    x, runs, page = K.view(kind, layouts[i])
    r = S.solve(kind, x, runs, page, model(), np.random.default_rng([*seed, K.KINDS.index(kind), i]), cfg["solver"])
    return {"score": r["score"] / len(x), "plain": "".join(chr(65 + int(c)) for c in r["plain"])}


# ---------------------------------------------------------------- statistics

def p_high(s: float, decoys: np.ndarray) -> float:
    return (1 + int((np.asarray(decoys) >= s).sum())) / (len(decoys) + 1)


def p_low(s: float, answers: np.ndarray) -> float:
    return (1 + int((np.asarray(answers) <= s).sum())) / (len(answers) + 1)


def level(plan: Dict, ledger_total: int) -> float:
    """Raw p that keeps the corrected p below alpha; the correction covers every counted trial in the ledger and the
    ones still planned, and can only grow."""
    return plan["decision"]["alpha"] / max(plan["decision"]["trials_corrected_for"], ledger_total)


def power(answers: Dict[str, np.ndarray], decoys: np.ndarray, lev: float, threshold: float) -> Dict:
    """Share of known answers (with reading errors) that would beat this decoy family. Genres count equally; the gate
    is judged on the pooled share. The interval counts a source file once: it succeeds only if both its texts do."""
    ok = {g: np.array([p_high(s, decoys) < lev for s in v]) for g, v in answers.items()}
    both = np.logical_and(*ok.values())
    share = float(np.mean([v.mean() for v in ok.values()]))
    return {"share": share, "by_genre": {g: {"share": float(v.mean()), "ci95": list(clopper_pearson(int(v.sum()), len(v), 0.95))}
                                         for g, v in ok.items()},
            "files_both_succeed": {"share": float(both.mean()), "ci95": list(clopper_pearson(int(both.sum()), len(both), 0.95))},
            "passes": share >= threshold}


def verdict(notes: Sequence[float], decoys: Dict[str, np.ndarray], answers: Dict[str, np.ndarray], gate: Dict[str, bool],
            lev: float, plan: Dict) -> str:
    """One verdict per cipher kind; it must hold in every reading."""
    d = plan["decision"]
    if not all(gate[f] for f in d["required_families"]):
        return "UNTESTABLE_AT_THIS_LENGTH"
    if all(p_low(s, answers[g]) <= d["reject_below"] for s in notes for g in answers):
        return "NOT_SUPPORTED"
    beats = all(p_high(s, decoys[f]) < lev for s in notes for f in decoys if gate[f])
    fits = all(max(p_low(s, answers[g]) for g in answers) > d["must_fit_above"] for s in notes)
    return "STATISTICALLY_SUPPORTED" if beats and fits and all(gate.values()) else "INCONCLUSIVE"
