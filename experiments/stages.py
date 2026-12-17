"""Stage-wise (cumulative) evaluation on the dev set (S01-S06), plus results per structural category.

Each stage adds one component of the proposed method on top of the previous one, so the
difference between consecutive rows is the contribution of that component:

    1  Keyword baseline            (diff query, term overlap)
    2  TF-IDF baseline             (diff query, cosine)
    3  Okapi BM25                  (k1=1.5, b=0.75, all field and role weights 1)
    4  + field weights (BM25F)
    5  + role weights              (query roles weighted)
    6  + task context              (neighbour names, weight 0.3)
    7  + LOSO-tuned k1, b          (k1=0.5, b=1.0)
    8  + migration path weight     (existing SQL migrations x0.5)  = proposed method

An extra row runs the full method with the query built from the whole new model instead of
the diff, to show the contribution of the change-based query.

The second table groups the dev scenarios by structural change category; the category is the
first label of `bpmn.structure.classify_changes` (not a hand-made list). A third table runs the
methods on the structural-coverage split `struct` (S11-S18), which is
not used for any tuning. The frozen test set (S07-S10) is never used.

Usage (repo root):  python experiments/stages.py [--latex]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from impact_retrieval.config import deep_merge, load_config  # noqa: E402
from impact_retrieval.evaluation import evaluate_scenario, split_scenarios  # noqa: E402
from impact_retrieval.pipeline import ImpactPipeline  # noqa: E402



def structure_of(pipe: ImpactPipeline, scenario_id: str) -> str:
    """Primary structural label of a scenario (first label of the automatic classification)."""
    labels = pipe.run_scenario(scenario_id, k=1).structure_labels
    return labels[0] if labels else "-"

PROPOSED = "+ migration path weight (proposed)"
COMMON = {"preprocessing": {"use_synonyms": False, "use_translation": False},
          "query": {"source": "diff"}}


def stages(base: dict) -> list[tuple[str, str, dict]]:
    fields = base["retrieval"]["field_weights"]
    roles = {r: w for r, w in base["query"]["weights"].items() if r != "task_context"}
    flat_f = {f: 1.0 for f in fields}
    flat_r = {r: 1.0 for r in roles}
    no_path = {p: 1.0 for p in base["retrieval"].get("path_weights") or {}}
    p0 = {"retrieval": {"bm25": {"k1": 1.5, "b": 0.75}, "path_weights": no_path},
          "query": {"weights": {"task_context": 0.0}}}
    okapi = deep_merge(p0, {"retrieval": {"field_weights": flat_f}, "query": {"weights": flat_r}})
    bm25f = deep_merge(p0, {"query": {"weights": flat_r}})
    roles_on = p0
    tc = deep_merge(p0, {"query": {"weights": {"task_context": 0.3}}})
    tuned = deep_merge(tc, {"retrieval": {"bm25": {"k1": 0.5, "b": 1.0}}})
    paths = deep_merge(tuned, {"retrieval": {"path_weights": base["retrieval"].get("path_weights") or {}}})
    return [
        ("Keyword baseline", "keyword", p0),
        ("TF-IDF baseline", "tfidf", p0),
        ("Okapi BM25", "bm25", okapi),
        ("+ field weights (BM25F)", "bm25", bm25f),
        ("+ role weights", "bm25", roles_on),
        ("+ task context", "bm25", tc),
        ("+ tuned k1, b", "bm25", tuned),
        (PROPOSED, "bm25", paths),
        ("proposed, query = whole new model", "bm25", deep_merge(paths, {"query": {"source": "new_model"}})),
    ]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--latex", action="store_true", help="also print LaTeX table rows")
    args = ap.parse_args()

    base = load_config(overrides=COMMON)
    ids = split_scenarios(ImpactPipeline(cfg=base), "dev")
    assert not set(ids) & set(split_scenarios(ImpactPipeline(cfg=base), "test")), "never the test set"
    STRUCTURE = {s: structure_of(ImpactPipeline(cfg=base), s) for s in ids}

    rows, per_scn = [], {}
    for name, method, ov in stages(base):
        pipe = ImpactPipeline(cfg=deep_merge(base, ov))
        res = [evaluate_scenario(pipe, s, method) for s in ids]
        fl = [r.file_level for r in res]
        fn = [r.function_level for r in res]
        rows.append((name, mean(e.at(5).precision for e in fl), mean(e.at(5).recall for e in fl),
                     mean(e.at(5).f1 for e in fl), mean(e.mrr for e in fl),
                     mean(e.at(5).precision for e in fn), mean(e.at(5).recall for e in fn),
                     mean(e.at(5).f1 for e in fn), mean(e.mrr for e in fn)))
        per_scn[name] = {r.scenario_id: (r.file_level.at(5).f1, r.function_level.at(5).f1) for r in res}

    print(f"\n## Stage-wise evaluation, dev set ({len(ids)} scenarios), k = 5\n")
    print("| Stage | File P | File R | File F1 | dF1 | File MRR | Fn P | Fn R | Fn F1 | Fn MRR |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    prev = None
    for r in rows:
        d = "" if prev is None else f"{r[3] - prev:+.3f}"
        print(f"| {r[0]} | " + " | ".join(f"{v:.3f}" for v in r[1:4]) + f" | {d} | "
              + " | ".join(f"{v:.3f}" for v in r[4:]) + " |")
        if "whole new model" not in r[0]:
            prev = r[3]

    proposed, whole, okapi = (per_scn[PROPOSED], per_scn["proposed, query = whole new model"],
                              per_scn["Okapi BM25"])
    print("\n## F1@5 per structural category (proposed method)\n")
    print("| Category | Scenarios | Okapi BM25 file | Proposed file | Whole-model query file | Proposed function |")
    print("|---|---|---|---|---|---|")
    cats = sorted(set(STRUCTURE[s] for s in ids))
    for c in cats:
        ss = [s for s in ids if STRUCTURE[s] == c]
        print(f"| {c} | {', '.join(ss)} | {mean(okapi[s][0] for s in ss):.3f} | {mean(proposed[s][0] for s in ss):.3f} "
              f"| {mean(whole[s][0] for s in ss):.3f} | {mean(proposed[s][1] for s in ss):.3f} |")

    if args.latex:
        print("\n% stage rows")
        prev = None
        for r in rows:
            d = "--" if prev is None or "whole new model" in r[0] else f"{r[3] - prev:+.3f}"
            print(f"{r[0]} & " + " & ".join(f"{v:.3f}" for v in r[1:4]) + f" & {d} & "
                  + " & ".join(f"{v:.3f}" for v in r[4:]) + r" \\")
            if "whole new model" not in r[0]:
                prev = r[3]
        print("\n% category rows")
        for c in cats:
            ss = [s for s in ids if STRUCTURE[s] == c]
            print(f"{c} & {', '.join(ss)} & {mean(okapi[s][0] for s in ss):.3f} & {mean(proposed[s][0] for s in ss):.3f} "
                  f"& {mean(whole[s][0] for s in ss):.3f} & {mean(proposed[s][1] for s in ss):.3f} \\\\")

    # ---- structural-coverage split: no tuning, methods as in the stage table --------------
    sids = split_scenarios(ImpactPipeline(cfg=base), "struct")
    if sids:
        sp = {s: structure_of(ImpactPipeline(cfg=base), s) for s in sids}
        chosen = {"Keyword baseline", "TF-IDF baseline", "+ role weights", "+ tuned k1, b", PROPOSED,
                  "proposed, query = whole new model"}
        print(f"\n## Structural-coverage split ({', '.join(f'{s} {sp[s]}' for s in sids)}), k = 5\n")
        print("| Method | File P | File R | File F1 | File MRR | Fn F1 | " + " | ".join(f"{s} file F1" for s in sids) + " |")
        print("|---|---|---|---|---|---|" + "---|" * len(sids))
        srows = []
        for name, method, ov in stages(base):
            if name not in chosen:
                continue
            pipe = ImpactPipeline(cfg=deep_merge(base, ov))
            res = [evaluate_scenario(pipe, s, method) for s in sids]
            fl = [r.file_level for r in res]
            row = (name, mean(e.at(5).precision for e in fl), mean(e.at(5).recall for e in fl),
                   mean(e.at(5).f1 for e in fl), mean(e.mrr for e in fl),
                   mean(r.function_level.at(5).f1 for r in res), [e.at(5).f1 for e in fl])
            srows.append(row)
            print(f"| {name} | " + " | ".join(f"{v:.3f}" for v in row[1:6]) + " | "
                  + " | ".join(f"{v:.3f}" for v in row[6]) + " |")
        if args.latex:
            print("\n% struct rows")
            for r in srows:
                print(f"{r[0]} & " + " & ".join(f"{v:.3f}" for v in r[1:6]) + " & "
                      + " & ".join(f"{v:.3f}" for v in r[6]) + r" \\")
    return 0


if __name__ == "__main__":
    sys.exit(main())
