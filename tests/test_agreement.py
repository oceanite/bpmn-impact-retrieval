import sys
from pathlib import Path

import pytest

from impact_retrieval.evaluation.agreement import cohen_kappa, percent_agreement

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments"))
from coverage import coverage_matrix, covered_columns  # noqa: E402


def test_perfect_agreement():
    a = ["keep", "drop", "keep"]
    assert percent_agreement(a, a) == 1.0
    assert cohen_kappa(a, a) == 1.0


def test_kappa_textbook_example():
    # 50 items: both keep 20, both drop 15, A keep/B drop 5, A drop/B keep 10
    a = ["keep"] * 20 + ["drop"] * 15 + ["keep"] * 5 + ["drop"] * 10
    b = ["keep"] * 20 + ["drop"] * 15 + ["drop"] * 5 + ["keep"] * 10
    assert percent_agreement(a, b) == pytest.approx(0.7)
    # p_e = 0.5*0.6 + 0.5*0.4 = 0.5  -> kappa = (0.7 - 0.5) / 0.5
    assert cohen_kappa(a, b) == pytest.approx(0.4)


def test_kappa_single_category_and_errors():
    assert cohen_kappa(["keep"] * 3, ["keep"] * 3) == 1.0
    with pytest.raises(ValueError):
        cohen_kappa(["keep"], ["keep", "drop"])
    with pytest.raises(ValueError):
        percent_agreement([], [])


def test_coverage_needs_an_answer_key():
    labels = {"S1": ["SEQ-U"], "S2": ["NP-AND-U", "XOR-I"], "S3": ["OR-I"]}
    m = coverage_matrix(labels, {"S1": 3, "S2": 2, "S3": 0})
    assert m["SEQ"]["U"] == ["S1"] and m["NP-AND"]["U"] == ["S2"] and m["XOR"]["I"] == ["S2"]
    cov = covered_columns(m)
    assert cov["NP"] == ["U"] and cov["XOR"] == ["I"]
    assert cov["OR"] == []          # S3 has no answer key, so OR is not covered
