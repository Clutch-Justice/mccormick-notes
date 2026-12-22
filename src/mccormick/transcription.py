"""Reading, aligning and reconciling transcriptions of the notes.

A raw file has one line per row: `<line id> <text>`. In the text, [A|B] is an uncertain character with the likeliest
reading first (an empty option means "possibly nothing"), `?` is illegible, a space is a visible gap. A line becomes a
list of cells; each cell holds its options and whether a gap precedes it. Cell k of line P1.02 has ID P1.02:k.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Tuple

TOKEN = re.compile(r"\[([^\]]*)\]|(.)")
LINE_ID = re.compile(r"P[12]\.\d\d[b]?")
Cell = Dict


def parse_line(text: str) -> List[Cell]:
    cells, gap = [], False
    for m in TOKEN.finditer(text):
        if m.group(2) == " ":
            gap = True
            continue
        opts = m.group(1).split("|") if m.group(1) is not None else [m.group(2)]
        opts = [o.upper() for o in opts]
        if len(set(opts)) != len(opts) or not opts[0]:
            raise ValueError(f"bad options {opts}")
        cells.append({"options": opts, "gap_before": gap and bool(cells)})
        gap = False
    return cells


def load_raw(path: Path) -> Dict[str, List[Cell]]:
    out: Dict[str, List[Cell]] = {}
    for row in Path(path).read_text().splitlines():
        if not row.strip() or row.startswith("#"):
            continue
        lid, text = row.split(" ", 1)
        if not LINE_ID.fullmatch(lid) or lid in out:
            raise ValueError(f"bad or repeated line id {lid}")
        out[lid] = parse_line(text)
    return out


def primary(cells: List[Cell], gaps: bool = False) -> str:
    return "".join((" " if gaps and c["gap_before"] else "") + c["options"][0] for c in cells)


def align(ref: List[Cell], other: List[Cell]) -> List[Tuple[int | None, str]]:
    """Cheapest alignment of `other` (single readings) to `ref` cells: pairs (ref index or None, other's text).

    Costs: 0 if other equals the first option, 0.1 if it equals a later option, 1 for a substitution or an extra or
    missing character. A cell option may span several characters. Gaps between groups are ignored."""
    b = [c["options"][0] for c in other]
    n, m = len(ref), len(b)
    INF = float("inf")
    D = [[INF] * (m + 1) for _ in range(n + 1)]
    back: List[List[tuple | None]] = [[None] * (m + 1) for _ in range(n + 1)]
    D[0][0] = 0.0
    for i in range(n + 1):
        for j in range(m + 1):
            if D[i][j] == INF:
                continue
            moves = []
            if i < n:
                opts = ref[i]["options"]
                for k, o in enumerate(opts):
                    if "".join(b[j:j + len(o)]) == o and j + len(o) <= m:
                        moves.append((i + 1, j + len(o), 0.0 if k == 0 else 0.1))
                if j < m:
                    moves.append((i + 1, j + 1, 1.0))
                moves.append((i + 1, j, 1.0))
            if j < m:
                moves.append((i, j + 1, 1.0))
            for a, c, w in moves:
                if D[i][j] + w < D[a][c] - 1e-9:
                    D[a][c] = D[i][j] + w
                    back[a][c] = (i, j)
    out, i, j = [], n, m
    while (i, j) != (0, 0):
        pi, pj = back[i][j]
        out.append((pi if i > pi else None, "".join(b[pj:j])))
        i, j = pi, pj
    return out[::-1]


def compare(ref: Dict[str, List[Cell]], other: Dict[str, List[Cell]], name: str) -> List[Dict]:
    """Every character disagreement between `other` and the first options of `ref`."""
    rows = []
    for lid, cells in ref.items():
        if lid not in other:
            rows.append({"variant": name, "cell": lid, "project": primary(cells), "options": "", "published": "",
                         "kind": "line_missing"})
            continue
        last = 0
        for idx, text in align(cells, other[lid]):
            if idx is None:
                rows.append({"variant": name, "cell": f"{lid}:{last}+", "project": "", "options": "", "published": text,
                             "kind": "extra_character"})
                continue
            last = idx + 1
            opts = cells[idx]["options"]
            if text == opts[0]:
                continue
            kind = "within_options" if text in opts else ("illegible_in_published" if text == "?" else
                                                          "missing_character" if text == "" else "outside_options")
            rows.append({"variant": name, "cell": f"{lid}:{last}", "project": opts[0], "options": "|".join(opts),
                         "published": text, "kind": kind})
    return rows
