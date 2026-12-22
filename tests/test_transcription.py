import csv
import json
import re

import pytest

from mccormick import transcription as T
from mccormick.runmeta import ROOT, load_config, sha256_file

D = ROOT / "transcriptions"


def test_parse_and_gaps():
    c = T.parse_line("A[B|C|] D")
    assert [x["options"] for x in c] == [["A"], ["B", "C", ""], ["D"]]
    assert T.primary(c) == "ABD" and T.primary(c, gaps=True) == "AB D"
    for bad in ["[|A]", "[A|A]"]:
        with pytest.raises(ValueError):
            T.parse_line(bad)


@pytest.mark.parametrize("ref,other,want", [
    ("AB C", "ABC", []), ("A[B|D]C", "ADC", ["within_options"]), ("ABC", "AXC", ["outside_options"]),
    ("ABC", "AC", ["missing_character"]), ("ABC", "ABXC", ["extra_character"]), ("A[W|UN]C", "AUNC", ["within_options"]),
    ("ABC", "A?C", ["illegible_in_published"])])
def test_compare(ref, other, want):
    assert [r["kind"] for r in T.compare({"P1.01": T.parse_line(ref)}, {"P1.01": T.parse_line(other)}, "x")] == want


def test_alignment_rebuilds_the_published_line():
    p, s = (T.load_raw(D / "raw" / f) for f in ("project_first_reading.txt", "schmeh_2018.txt"))
    for lid in s:
        assert "".join(t for _, t in T.align(p[lid], s[lid])) == T.primary(s[lid])


def test_frozen_files_unchanged():
    f = json.loads((D / "FROZEN.json").read_text())["sha256"]
    assert {k: sha256_file(ROOT / k) for k in f} == f


def test_reconciled_keeps_every_project_option_and_cell():
    p = T.load_raw(D / "raw/project_first_reading.txt")
    r = {x["line"]: x["cells"] for x in json.loads((D / "reconciled.json").read_text())["lines"]}
    assert list(r) == list(p)
    for lid in p:
        assert len(r[lid]) == len(p[lid])
        for i, (a, b) in enumerate(zip(p[lid], r[lid]), 1):
            assert set(a["options"]) <= set(b["options"]) and b["id"] == f"{lid}:{i}"


def test_every_disagreement_has_a_verdict_and_layout_cells_exist():
    rows = list(csv.DictReader(open(D / "disagreements.csv")))
    assert rows and all(r["verdict"] for r in rows)
    p = T.load_raw(D / "raw/project_first_reading.txt")
    lay = load_config(ROOT / "configs/phase1/layout.yaml")
    for page in ("page1", "page2"):
        for cell, char in lay[page]["overwritten"].items():
            lid, i = cell.split(":")
            assert p[lid][int(i) - 1]["options"][0] == char, cell
    assert sorted(x for r in lay["page2"]["enclosed_regions"] for x in r["lines"]) == sorted(x for x in p if x[1] == "2")


def test_images_match_recorded_hashes_when_present():
    text = (ROOT / "sources/SOURCES.md").read_text()
    recorded = re.findall(r"\| `(sources/[^`]+)` \| `([0-9a-f]{64})`", text)
    assert len(recorded) == 3
    for path, sha in recorded:
        if (ROOT / path).exists():
            assert sha256_file(ROOT / path) == sha
