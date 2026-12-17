"""Structural coverage matrix: which change categories the scenarios cover, with evidence.

For every scenario the labels come from the automatic classifier
(`bpmn.structure.classify_changes`, summarised as in the impact report), never from a
hand-made list. A category counts as covered ("This work" row of the research-gap table)
when at least one scenario carries it AND that scenario has answer-key entries.

Prints, per category (SEQ, XOR, AND, OR, NFC, SKIP, REDO, SWI, NP) and kind (I/U/D), the
scenarios that carry it, their split and their answer-key size, followed by the row of
check marks for the research-gap table.

Usage (repo root):  python experiments/coverage.py [--split all|dev|test|struct] [--latex]
"""
from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from impact_retrieval.config import resolve_path  # noqa: E402
from impact_retrieval.evaluation import load_ground_truth, split_scenarios  # noqa: E402
from impact_retrieval.pipeline import ImpactPipeline  # noqa: E402

# Columns of the research-gap table (Table 1) and the categories that tick each of them.
COLUMNS = {"SEQ": ("SEQ",), "XOR": ("XOR",), "AND": ("AND",), "OR": ("OR",), "NFC": ("NFC",),
           "SKIP": ("SKIP",), "REDO": ("REDO",), "SWI": ("SWI",), "NP": ("NP-AND", "NP-OR")}
KINDS = ("I", "U", "D")


def coverage_matrix(labels: dict[str, list[str]], key_size: dict[str, int]) -> dict[str, dict[str, list[str]]]:
    """category -> kind -> scenario ids, counting only scenarios with answer-key entries."""
    out: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    for sid in sorted(labels):
        if key_size.get(sid, 0) == 0:
            continue
        for label in labels[sid]:
            category, kind = label.rsplit("-", 1)
            if sid not in out[category][kind]:
                out[category][kind].append(sid)
    return out


def covered_columns(matrix: dict[str, dict[str, list[str]]]) -> dict[str, list[str]]:
    """Table-1 column -> covered kinds such as ['I', 'U'] (empty list = not covered)."""
    return {col: [k for k in KINDS if any(matrix.get(c, {}).get(k) for c in cats)]
            for col, cats in COLUMNS.items()}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--split", default="all", help="all (default), dev, test or struct")
    ap.add_argument("--latex", action="store_true", help="also print the LaTeX cells of the 'This work' row")
    args = ap.parse_args()

    pipe = ImpactPipeline()
    ids = split_scenarios(pipe, args.split)
    truth = load_ground_truth(resolve_path(pipe.cfg, "ground_truth"))
    splits = {s: name for name, members in (pipe.cfg["evaluation"].get("splits") or {}).items() for s in members}
    labels = {s: list(pipe.run_scenario(s, k=1).structure_labels) for s in ids}
    size = {s: len(truth.get(s, [])) for s in ids}
    matrix = coverage_matrix(labels, size)

    print(f"## Scenario labels ({args.split}, {len(ids)} scenarios)\n")
    print("| Scenario | Split | Labels (classifier) | Answer-key entries |")
    print("|---|---|---|---|")
    for s in ids:
        print(f"| {s} | {splits.get(s, '-')} | {', '.join(labels[s]) or '-'} | {size[s]} |")

    print("\n## Coverage matrix (scenarios with answer-key entries)\n")
    print("| Category | I | U | D |")
    print("|---|---|---|---|")
    for col, cats in COLUMNS.items():
        for c in cats:
            cells = [", ".join(matrix.get(c, {}).get(k, [])) or "-" for k in KINDS]
            print(f"| {c} | " + " | ".join(cells) + " |")

    cov = covered_columns(matrix)
    print("\n## 'This work' row of the research-gap table\n")
    print("| " + " | ".join(COLUMNS) + " |")
    print("|" + "---|" * len(COLUMNS))
    print("| " + " | ".join(("yes (" + "/".join(cov[c]) + ")") if cov[c] else "no" for c in COLUMNS) + " |")
    print(f"\nCovered: {sum(bool(v) for v in cov.values())}/{len(COLUMNS)}")
    if args.latex:
        print("\n% This work row cells (SEQ ... NP)")
        print(" & ".join(r"$\checkmark$" if cov[c] else "--" for c in COLUMNS))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
