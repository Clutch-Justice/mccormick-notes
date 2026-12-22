"""Decoys matched to a text's length, line structure and character set.

A text is a list of lines, each a list of tokens. Every generator returns lines of exactly the same lengths.
Adapted from vendored zodiac/phase5.py (make_control, encipher), which handles one unbroken A-Z sequence. The Phase 2
families that have no upstream counterpart (Markov null, abbreviated English) are not built yet.
"""
from __future__ import annotations

from typing import Hashable, List, Sequence, Tuple

import numpy as np

from . import VENDOR  # noqa: F401
from zodiac.phase5 import FAMILY_SPECS

Lines = List[List[Hashable]]
FAMILIES = ["C1_uniform", "C1m_surjective", "C2_profile"]


def flatten(lines: Sequence[Sequence[Hashable]]) -> List[Hashable]:
    return [t for line in lines for t in line]


def reflow(tokens: Sequence[Hashable], lengths: Sequence[int]) -> Lines:
    """Cut a token sequence into lines of the given lengths."""
    if len(tokens) != sum(lengths):
        raise ValueError("token count differs from the layout")
    out, i = [], 0
    for n in lengths:
        out.append(list(tokens[i:i + n]))
        i += n
    return out


def make_decoy(family: str, lines: Sequence[Sequence[Hashable]], rng: np.random.Generator) -> Lines:
    """C1_uniform: iid uniform over the distinct tokens. C1m_surjective: uniform, every distinct token used.
    C2_profile: the text's own tokens, shuffled."""
    seq = flatten(lines)
    alphabet = list(dict.fromkeys(seq))
    N, S = len(seq), len(alphabet)
    if family == "C1_uniform":
        ids = rng.integers(0, S, N)
    elif family == "C1m_surjective":
        ids = rng.permutation(np.concatenate([np.arange(S), rng.integers(0, S, N - S)]))
    elif family == "C2_profile":
        index = {t: i for i, t in enumerate(alphabet)}
        ids = rng.permutation(np.array([index[t] for t in seq], dtype=np.int64))
    else:
        raise ValueError(family)
    return reflow([alphabet[i] for i in ids], [len(line) for line in lines])


def encipher(codes: np.ndarray, size: int, family: str, rng: np.random.Generator, freq: np.ndarray,
             K_range: Tuple[int, int]) -> np.ndarray:
    """Encipher plaintext codes 0..size-1. With size 26 this equals the vendored A-Z version draw for draw."""
    x = np.asarray(codes, dtype=np.int64)
    if len(x) and not (0 <= x.min() and x.max() < size):
        raise ValueError("code outside the alphabet")
    if family == "homophonic":
        K = int(rng.integers(K_range[0], K_range[1] + 1))
        k = np.maximum(1, np.round(K * np.asarray(freq))).astype(np.int64)
        base = np.r_[0, np.cumsum(k)[:-1]]
        return base[x] + (rng.random(len(x)) * k[x]).astype(np.int64)
    _, p = FAMILY_SPECS[family]
    perms = np.stack([rng.permutation(size) for _ in range(p)])
    r = np.arange(len(x)) % p
    return r * size + perms[r, x]
