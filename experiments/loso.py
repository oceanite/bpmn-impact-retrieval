"""True leave-one-scenario-out (LOSO) selection of BM25 k1/b, per configuration variant.

For each fold, one dev scenario is held out; the (k1, b) combination with the highest mean
file-level F1@5 on the other five scenarios is selected and then scored on the held-out
scenario. The LOSO estimate is the mean of the six held-out scores. This differs from
``tune.py``, which ranks combinations by their mean over all six scenarios (no held-out step).

Ties on the training folds are common with six scenarios; they are broken by mean
file-level R@10 on the training folds, then by grid order (k1, b ascending). The number of
tied combinations is reported so the tie-break is visible.

Each variant is tuned on its own, so comparing variants is fair:
    BM25F       field weights from config, task context 0.3       (the proposed method)
    plain BM25  every field weight 1, task context 0.3
    flat roles  field weights from config, every role weight 1
    Okapi BM25  every field weight 1 and every role weight 1

The frozen test set (S07-S10) is never used.

Usage (from the repo root):
    python experiments/loso.py
    python experiments/loso.py --variants BM25F "plain BM25"
"""
from __future__ import annotations

import argparse
import sys
from itertools import product
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from impact_retrieval.config import deep_merge, load_config  # noqa: E402
from impact_retrieval.evaluation import evaluate_scenario, split_scenarios  # noqa: E402
from impact_retrieval.pipeline import ImpactPipeline  # noqa: E402

K1 = [0.5, 0.9, 1.2, 1.5, 2.0]
B = [0.3, 0.5, 0.75, 1.0]
COMMON = {"preprocessing": {"use_synonyms": False, "use_translation": False},
          "query": {"source": "diff", "weights": {"task_context": 0.3}}}


def variant_overrides(cfg: dict) -> dict[str, dict]:
    flat_fields = {f: 1.0 for f in cfg["retrieval"]["field_weights"]}
    flat_roles = {r: 1.0 for r, w in cfg["query"]["weights"].items() if w > 0}
    return {
        "BM25F": {},
        "plain BM25": {"retrieval": {"field_weights": flat_fields}},
        "flat roles": {"query": {"weights": flat_roles}},
        "Okapi BM25": {"retrieval": {"field_weights": flat_fields}, "query": {"weights": flat_roles}},
    }


def grid_scores(cfg: dict, ids: list[str], k1s: list[float], bs: list[float]) -> dict:
    """(k1, b) -> {scenario: (F1@5, R@10, P@5, R@5, fn F1@5)}, all at file level except fn."""
    table = {}
    for k1, b in product(k1s, bs):
        pipe = ImpactPipeline(cfg=deep_merge(cfg, {"retrieval": {"bm25": {"k1": k1, "b": b}}}))
        per = {}
        for s in ids:
            r = evaluate_scenario(pipe, s, "bm25")
            fl = r.file_level
            per[s] = (fl.at(5).f1, fl.at(10).recall, fl.at(5).precision, fl.at(5).recall, r.function_level.at(5).f1)
        table[(k1, b)] = per
    return table


def loso(table: dict, ids: list[str]) -> list[dict]:
    folds = []
    combos = sorted(table)
    for held in ids:
        train = [s for s in ids if s != held]
        key = {c: (mean(table[c][s][0] for s in train), mean(table[c][s][1] for s in train)) for c in combos}
        best_f1 = max(v[0] for v in key.values())
        tied = [c for c in combos if abs(key[c][0] - best_f1) < 1e-12]
        chosen = max(tied, key=lambda c: (key[c][1], -combos.index(c)))
        folds.append({"held_out": held, "chosen": chosen, "tied": len(tied), "train_f1": best_f1,
                      "held_f1": table[chosen][held][0], "held_p": table[chosen][held][2],
                      "held_r": table[chosen][held][3], "held_fn": table[chosen][held][4]})
    return folds


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--variants", nargs="+")
    ap.add_argument("--k1", nargs="+", type=float, default=K1)
    ap.add_argument("--b", nargs="+", type=float, default=B)
    args = ap.parse_args()

    base = load_config(overrides=COMMON)
    ids = split_scenarios(ImpactPipeline(cfg=base), "dev")
    all_variants = variant_overrides(base)
    names = args.variants or list(all_variants)
    summary = []
    for name in names:
        cfg = deep_merge(base, all_variants[name])
        table = grid_scores(cfg, ids, sorted(args.k1), sorted(args.b))
        folds = loso(table, ids)
        best_on_all = max(sorted(table), key=lambda c: mean(table[c][s][0] for s in ids))
        print(f"\n## {name}: LOSO folds (selection by file-level F1@5 on the other five)\n")
        print("| held out | chosen k1, b | tied combos | train F1@5 | held-out F1@5 |")
        print("|---|---|---|---|---|")
        for f in folds:
            print(f"| {f['held_out']} | {f['chosen'][0]}, {f['chosen'][1]} | {f['tied']} "
                  f"| {f['train_f1']:.3f} | {f['held_f1']:.3f} |")
        est = mean(f["held_f1"] for f in folds)
        all6 = mean(table[best_on_all][s][0] for s in ids)
        print(f"\nLOSO estimate F1@5 = {est:.3f}  (P@5 {mean(f['held_p'] for f in folds):.3f}, "
              f"R@5 {mean(f['held_r'] for f in folds):.3f}, fn F1@5 {mean(f['held_fn'] for f in folds):.3f}); "
              f"best on all six without holding out: k1={best_on_all[0]}, b={best_on_all[1]} -> {all6:.3f}")
        summary.append((name, est, all6, best_on_all, {f["chosen"] for f in folds}))

    print("\n## Summary (dev set, file level)\n")
    print("| variant | LOSO F1@5 | chosen (k1, b) over folds | best-on-all-six F1@5 (optimistic) |")
    print("|---|---|---|---|")
    for name, est, all6, best, chosen in summary:
        ch = "; ".join(f"{a}, {b}" for a, b in sorted(chosen))
        print(f"| {name} | {est:.3f} | {ch} | {all6:.3f} (k1={best[0]}, b={best[1]}) |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
