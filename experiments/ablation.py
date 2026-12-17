"""One-factor-at-a-time ablation of BM25F on the dev set (S01-S06).

Each variant changes exactly one thing relative to a reference configuration, so the
difference to the reference is the contribution of that one thing:

* ``plain BM25``        every field weight = 1 (no field weighting; Okapi BM25 over the
                        concatenated fields). Tests the claim that *field weighting* helps,
                        not just BM25 over TF-IDF.
* ``Okapi (flat)``      plain BM25 and every query role weight = 1 (equation reduces to Okapi BM25).
* ``flat roles``        every active query role weight = 1 (no role weighting).
* ``- role <r>``        role r removed from the query (weight 0).
* ``- field <f>``       field f removed from the index (weight 0).
* ``query: new model``  query built from every element of the new model instead of the diff.
                        Tests the claim that the *difference* is the useful query.

Two references are run (``--ref``):
    A  article baseline: k1=1.5, b=0.75, no task context          (Table 5, row A)
    C  tuned:            k1=0.5, b=1.0, task context 0.3          (Table 5, row C)

The frozen test set (S07-S10) is never used here.

Usage (from the repo root):
    python experiments/ablation.py                 # both references
    python experiments/ablation.py --ref C
Writes experiments/results/ablation.csv (per scenario) and prints Markdown tables.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from impact_retrieval.config import deep_merge, load_config  # noqa: E402
from impact_retrieval.evaluation import evaluate_scenario, split_scenarios  # noqa: E402
from impact_retrieval.pipeline import ImpactPipeline  # noqa: E402

REFERENCES = {
    "A": {"label": "A: baseline (k1=1.5, b=0.75, no task context)",
          "overrides": {"retrieval": {"bm25": {"k1": 1.5, "b": 0.75}},
                        "query": {"weights": {"task_context": 0.0}}}},
    "C": {"label": "C: tuned (k1=0.5, b=1.0, task context 0.3)",
          "overrides": {"retrieval": {"bm25": {"k1": 0.5, "b": 1.0}},
                        "query": {"weights": {"task_context": 0.3}}}},
}
# Things every reference shares, so no variant is affected by optional extras.
COMMON = {"preprocessing": {"use_synonyms": False, "use_translation": False},
          "query": {"source": "diff"}}


def variants(ref_cfg: dict) -> list[tuple[str, dict]]:
    roles = {r: w for r, w in ref_cfg["query"]["weights"].items() if w > 0}
    fields = dict(ref_cfg["retrieval"]["field_weights"])
    flat_fields = {f: 1.0 for f in fields}
    flat_roles = {r: 1.0 for r in roles}
    out: list[tuple[str, dict]] = [
        ("reference", {}),
        ("plain BM25 (all field weights 1)", {"retrieval": {"field_weights": flat_fields}}),
        ("Okapi BM25 (fields and roles 1)", {"retrieval": {"field_weights": flat_fields},
                                             "query": {"weights": flat_roles}}),
        ("flat roles (all role weights 1)", {"query": {"weights": flat_roles}}),
        ("query: whole new model (no diff)", {"query": {"source": "new_model"}}),
    ]
    out += [(f"- role {r}", {"query": {"weights": {r: 0.0}}}) for r in roles]
    out += [(f"- field {f}", {"retrieval": {"field_weights": {f: 0.0}}}) for f in fields]
    return out


def run(ref_key: str, scenario_ids: list[str] | None, writer) -> None:
    ref = REFERENCES[ref_key]
    ref_cfg = load_config(overrides=deep_merge(COMMON, ref["overrides"]))
    ids = scenario_ids or split_scenarios(ImpactPipeline(cfg=ref_cfg), "dev")
    rows, ref_f1 = [], None
    for name, ov in variants(ref_cfg):
        pipe = ImpactPipeline(cfg=deep_merge(ref_cfg, ov))
        res = [evaluate_scenario(pipe, s, "bm25") for s in ids]
        f5 = [r.file_level.at(5).f1 for r in res]
        if ref_f1 is None:
            ref_f1 = f5
        row = {
            "variant": name,
            "P@5": mean(r.file_level.at(5).precision for r in res),
            "R@5": mean(r.file_level.at(5).recall for r in res),
            "F1@5": mean(f5),
            "R@10": mean(r.file_level.at(10).recall for r in res),
            "MRR": mean(r.file_level.mrr for r in res),
            "fn F1@5": mean(r.function_level.at(5).f1 for r in res),
            "fn F1@10": mean(r.function_level.at(10).f1 for r in res),
            "changed": sum(abs(a - b) > 1e-9 for a, b in zip(f5, ref_f1)),
        }
        rows.append(row)
        for r in res:
            for ev in (r.file_level, r.function_level):
                for c in ev.cutoffs:
                    writer.writerow([ref_key, name, r.scenario_id, ev.level, c.k, f"{c.precision:.4f}",
                                     f"{c.recall:.4f}", f"{c.f1:.4f}", f"{ev.mrr:.4f}"])

    base = rows[0]["F1@5"]
    print(f"\n## {ref['label']} - mean over {len(ids)} dev scenarios\n")
    print("| Variant | P@5 | R@5 | F1@5 | dF1@5 | R@10 | MRR | fn F1@5 | fn F1@10 | scenarios changed |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        delta = "" if r is rows[0] else f"{r['F1@5'] - base:+.3f}"
        print(f"| {r['variant']} | {r['P@5']:.3f} | {r['R@5']:.3f} | {r['F1@5']:.3f} | {delta} | {r['R@10']:.3f} "
              f"| {r['MRR']:.3f} | {r['fn F1@5']:.3f} | {r['fn F1@10']:.3f} | {r['changed']}/{len(ids)} |")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ref", nargs="+", choices=sorted(REFERENCES), default=sorted(REFERENCES))
    ap.add_argument("--scenarios", nargs="+", help="subset of the dev set (default: all of S01-S06)")
    args = ap.parse_args()

    dev = set(split_scenarios(ImpactPipeline(), "dev"))
    if args.scenarios and not set(args.scenarios) <= dev:
        ap.error(f"ablation runs on the dev set only ({sorted(dev)}); the test set stays frozen")

    out = ROOT / "experiments" / "results"
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "ablation.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["reference", "variant", "scenario", "level", "k", "precision", "recall", "f1", "mrr"])
        for ref in args.ref:
            run(ref, args.scenarios, w)
    print(f"\nper-scenario rows: {out / 'ablation.csv'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
