"""Final, one-time evaluation on the frozen test set S07-S10 (run once, 2026-12-17).

Uses exactly the configurations of experiments/stages.py (same baselines and the same
proposed method, k1=0.5, b=1.0, migration path weight), so the test numbers are directly
comparable with the development tables of the paper. Nothing in the method may be changed
because of these numbers.

Usage (repo root):  python experiments/test_final.py [--latex]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from statistics import mean, median

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from impact_retrieval.config import deep_merge, load_config  # noqa: E402
from impact_retrieval.evaluation import evaluate_scenario, split_scenarios  # noqa: E402
from impact_retrieval.pipeline import ImpactPipeline  # noqa: E402
from stages import COMMON, PROPOSED, stages  # noqa: E402

SHOWN = ("Keyword baseline", "TF-IDF baseline", "Okapi BM25", "+ field weights (BM25F)", PROPOSED,
         "proposed, query = whole new model")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--latex", action="store_true")
    args = ap.parse_args()

    base = load_config(overrides=COMMON)
    ids = split_scenarios(ImpactPipeline(cfg=base), "test")
    assert ids == ["S07", "S08", "S09", "S10"], ids
    rows, per = [], {}
    for name, method, ov in stages(base):
        if name not in SHOWN:
            continue
        pipe = ImpactPipeline(cfg=deep_merge(base, ov))
        res = [evaluate_scenario(pipe, s, method) for s in ids]
        fl, fn = [r.file_level for r in res], [r.function_level for r in res]
        rows.append((name,
                     mean(e.at(5).precision for e in fl), mean(e.at(5).recall for e in fl),
                     mean(e.at(5).f1 for e in fl), mean(e.mrr for e in fl), mean(e.at(5).fpr for e in fl),
                     mean(e.at(5).precision for e in fn), mean(e.at(5).recall for e in fn),
                     mean(e.at(5).f1 for e in fn), mean(e.mrr for e in fn),
                     median(r.report.latency_ms for r in res)))
        per[name] = {r.scenario_id: (r.file_level.at(5).f1, r.function_level.at(5).f1, r.file_level.mrr)
                     for r in res}

    print(f"## Frozen test set ({', '.join(ids)}), k = 5\n")
    print("| Method | File P | File R | File F1 | File MRR | File FPR | Fn P | Fn R | Fn F1 | Fn MRR | Latency ms (median) |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        print(f"| {r[0]} | " + " | ".join(f"{v:.3f}" for v in r[1:5]) + f" | {r[5]:.4f} | "
              + " | ".join(f"{v:.3f}" for v in r[6:10]) + f" | {r[10]:.1f} |")
    print("\n## File-level F1@5 / function-level F1@5 / file MRR per scenario\n")
    print("| Method | " + " | ".join(ids) + " |")
    print("|---|" + "---|" * len(ids))
    for name in per:
        print(f"| {name} | " + " | ".join("{:.3f} / {:.3f} / {:.2f}".format(*per[name][s]) for s in ids) + " |")
    if args.latex:
        print("\n% test rows: method & file P & R & F1 & MRR & fn P & R & F1")
        for r in rows:
            print(f"{r[0]} & " + " & ".join(f"{v:.3f}" for v in (*r[1:5], *r[6:9])) + r" \\")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
