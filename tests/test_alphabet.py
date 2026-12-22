import numpy as np
import pytest

from mccormick import synthetic
from mccormick.alphabet import Alphabet, fit_lm
from mccormick.runmeta import ROOT, load_config
from zodiac.lm import LETTERS, NgramLM

AB = Alphabet.from_config(load_config(ROOT / "configs/phase0/alphabet.yaml"))


def test_normalise_keeps_digits_and_punctuation():
    assert AB.normalise("a (1/2) cup - soap!") == "A(1/2)CUP-SOAP"
    assert AB.normalise_lines("one\n\n ! \n(2)") == ["ONE", "(2)"]


def test_encode_rejects_unknown_and_round_trips():
    lm = fit_lm(AB, 2, ["ABC123()"])
    s = "A1(2/3)-Z"
    assert lm.decode(AB.encode(s)) == s and (lm.encode(s) == AB.encode(s)).all()
    with pytest.raises(ValueError):
        AB.encode("a")


def test_bad_alphabets_rejected():
    for bad in ["AAB", "AB C", "abc", "É"]:
        with pytest.raises(ValueError):
            Alphabet(bad)


@pytest.mark.parametrize("order", [1, 2, 3])
def test_wide_model_normalises(order):
    rng = np.random.default_rng(0)
    lm = fit_lm(AB, order, [AB.normalise(x) for x in synthetic.lines(rng, 200)])
    for t in lm.tables:
        assert np.allclose((10.0 ** t.astype(float).reshape(-1, AB.size)).sum(1), 1.0, atol=1e-5)


def test_same_as_vendored_model_on_letters():
    text = "THEQUICKBROWNFOXJUMPSOVERTHELAZYDOG" * 5
    a, b = fit_lm(Alphabet(LETTERS), 3, [text]), NgramLM(3).fit([text]).float32_tables()
    assert all((x == y).all() for x, y in zip(a.tables, b.tables))


def test_oversized_model_refused():
    with pytest.raises(MemoryError):
        fit_lm(AB, 6, ["A"])


def test_synthetic_text_fits_alphabet_and_is_seeded():
    f = lambda: synthetic.text(np.random.default_rng(4), AB.normalise, 90)  # noqa: E731
    assert f() == f() and len(f()) == 90 and set(f()) <= set(AB.chars)
    big = "".join(AB.normalise(x) for x in synthetic.lines(np.random.default_rng(0), 500))
    assert any(c.isdigit() for c in big) and "(" in big
