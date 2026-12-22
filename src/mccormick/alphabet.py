"""Letters + digits + punctuation alphabets, and language models over them.

The vendored NgramLM and solvers accept any alphabet size; the vendored text cleaning and encipherment assume A-Z.
This module replaces the parts that assume A-Z.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List

import numpy as np

from . import VENDOR  # noqa: F401  (puts the vendored library on the path)
from zodiac.lm import NgramLM


@dataclass(frozen=True)
class Alphabet:
    """An ordered set of single ASCII characters. Upper case only: normalise() folds case."""
    chars: str

    def __post_init__(self):
        if len(set(self.chars)) != len(self.chars):
            raise ValueError("duplicate character in alphabet")
        if not self.chars.isascii() or any(c.isspace() for c in self.chars) or self.chars != self.chars.upper():
            raise ValueError("alphabet must be upper-case ASCII without whitespace")

    @classmethod
    def from_config(cls, cfg: dict) -> "Alphabet":
        return cls(cfg["letters"] + cfg["digits"] + cfg["punctuation"])

    @property
    def size(self) -> int:
        return len(self.chars)

    def normalise(self, text: str) -> str:
        """Fold case and drop every character outside the alphabet (spaces and line breaks included)."""
        keep = set(self.chars)
        return "".join(c for c in text.upper() if c in keep)

    def normalise_lines(self, text: str) -> List[str]:
        """As normalise, line by line; lines left empty are dropped."""
        return [x for x in (self.normalise(line) for line in text.splitlines()) if x]

    def encode(self, s: str) -> np.ndarray:
        index = {c: i for i, c in enumerate(self.chars)}
        try:
            return np.array([index[c] for c in s], dtype=np.int64)
        except KeyError as e:
            raise ValueError(f"character {e} outside the alphabet") from None

    def frequencies(self, texts: Iterable[str]) -> np.ndarray:
        n = np.zeros(self.size)
        for t in texts:
            n += np.bincount(self.encode(t), minlength=self.size)
        return n / n.sum()


def fit_peak_bytes(size: int, order: int) -> int:
    """Approximate peak memory of NgramLM.fit: about four float64 arrays of size**order cells."""
    return 4 * 8 * size ** order


def fit_lm(alphabet: Alphabet, order: int, texts: Iterable[str], max_bytes: int = 2 * 1024 ** 3) -> NgramLM:
    """Fit the vendored Witten-Bell model over `alphabet`; tables are float32, as in Project Zodiac amendment 4.

    Tables are dense, so memory grows as size**order. Refuses a model that would not fit rather than swapping."""
    need = fit_peak_bytes(alphabet.size, order)
    if need > max_bytes:
        raise MemoryError(f"order {order} over {alphabet.size} symbols needs about {need / 1024 ** 3:.1f} GiB "
                          f"(limit {max_bytes / 1024 ** 3:.1f} GiB)")
    return NgramLM(order, alphabet.chars).fit(texts).float32_tables()
