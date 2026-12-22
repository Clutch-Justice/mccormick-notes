"""Synthetic list-like English for testing code. No corpus, names or places: a fixed list of everyday words."""
from __future__ import annotations

from typing import List

import numpy as np

QTY = ["{n}", "{n} BOXES OF", "{n} BAGS OF", "{n}/{m} CUP", "(ABOUT {n})", "NO. {n}", "ONE", "TWO", "SOME", "MORE", "THE", "A"]
THING = ["BREAD", "MILK", "PAPER", "NAILS", "PAINT", "SOAP", "BEANS", "RICE", "WIRE", "TAPE", "SHIRTS", "SOCKS", "COFFEE",
         "SUGAR", "APPLES", "BATTERIES", "THREAD", "BUTTONS", "SALT & PEPPER", "DISH TOWELS"]
REST = ["", " - GET THIS WEEK", ", THEN PUT AWAY", " (NOT THE OLD ONE)", " + {n} MORE", ": CHECK FIRST", " FOR THE KITCHEN",
        ", IF THERE IS TIME", " - DON'T FORGET", " $ {n}.{m}", " AT {n}:{m}0", " # {n}"]


def lines(rng: np.random.Generator, n: int) -> List[str]:
    def pick(xs):
        return xs[int(rng.integers(len(xs)))]
    return [(pick(QTY) + " " + pick(THING) + pick(REST)).replace("{n}", str(rng.integers(1, 40)))
            .replace("{m}", str(rng.integers(1, 6))) for _ in range(n)]


def text(rng: np.random.Generator, normalise, length: int) -> str:
    """`length` consecutive characters starting at the beginning of a synthetic line."""
    out = ""
    while len(out) < length:
        out += normalise(lines(rng, 1)[0])
    return out[:length]
