"""Inter-rater agreement for answer-key reviews (percent agreement and Cohen's kappa).

Two reviewers judge the same items (answer-key rows) with a categorical decision such as
``keep`` or ``drop``. Only items judged by both reviewers are compared.

    p_o   = share of items with the same decision
    p_e   = sum over decisions c of  share_A(c) * share_B(c)
    kappa = (p_o - p_e) / (1 - p_e)

When both reviewers use a single decision for everything, p_e = 1 and kappa is undefined;
it is reported as 1.0 if they agree on every item and 0.0 otherwise.
"""
from __future__ import annotations

from collections import Counter
from typing import Sequence


def _pairs(a: Sequence[str], b: Sequence[str]) -> list[tuple[str, str]]:
    if len(a) != len(b):
        raise ValueError("both reviewers must judge the same items")
    return [(x, y) for x, y in zip(a, b)]


def percent_agreement(a: Sequence[str], b: Sequence[str]) -> float:
    pairs = _pairs(a, b)
    if not pairs:
        raise ValueError("no items judged by both reviewers")
    return sum(x == y for x, y in pairs) / len(pairs)


def cohen_kappa(a: Sequence[str], b: Sequence[str]) -> float:
    pairs = _pairs(a, b)
    if not pairs:
        raise ValueError("no items judged by both reviewers")
    n = len(pairs)
    p_o = sum(x == y for x, y in pairs) / n
    ca, cb = Counter(x for x, _ in pairs), Counter(y for _, y in pairs)
    p_e = sum((ca[c] / n) * (cb[c] / n) for c in set(ca) | set(cb))
    if p_e >= 1.0:
        return 1.0 if p_o == 1.0 else 0.0
    return (p_o - p_e) / (1 - p_e)
