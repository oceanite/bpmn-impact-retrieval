"""Week-14 dev-set analyses: synonym dictionary variants and an error analysis.

1. Synonyms: the proposed configuration with the dictionary off (reference), with the full
   dictionary, and with the dictionary minus the review->approve mapping.
2. Errors: false positives and false negatives of the proposed configuration at k=5,
   file level, per development scenario.

Dev split by default, or the structural-coverage split; the frozen test set is never used.
Usage (repo root):  python experiments/synonyms_errors.py [dev|struct]
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path
from statistics import mean

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from impact_retrieval.config import deep_merge, load_config  # noqa: E402
from impact_retrieval.evaluation import evaluate_scenario, split_scenarios  # noqa: E402
from impact_retrieval.pipeline import ImpactPipeline  # noqa: E402


def run(cfg, ids):
    pipe = ImpactPipeline(cfg=cfg)
    return [evaluate_scenario(pipe, s, "bm25") for s in ids]


def main() -> int:
    base = load_config()
    split = sys.argv[1] if len(sys.argv) > 1 else "dev"
    assert split in ("dev", "struct"), "the frozen test set is not used here"
    ids = split_scenarios(ImpactPipeline(cfg=base), split)
    syn = copy.deepcopy(base["preprocessing"]["synonyms"])
    no_review = {k: [v for v in vs if v != "review"] for k, vs in syn.items()}
    variants = [
        ("dictionary off (proposed)", {}),
        ("full dictionary", {"preprocessing": {"use_synonyms": True}}),
        ("without review->approve", {"preprocessing": {"use_synonyms": True, "synonyms": no_review}}),
    ]
    print(f"## Synonym dictionary ({split}, file level, k=5)\n")
    print("| Variant | P@5 | R@5 | F1@5 | MRR | fn F1@5 | " + " | ".join(ids) + " |")
    print("|---|---|---|---|---|---|" + "---|" * len(ids))
    for name, ov in variants:
        cfg = deep_merge(base, ov)
        if "synonyms" in ov.get("preprocessing", {}):
            cfg["preprocessing"]["synonyms"] = ov["preprocessing"]["synonyms"]
        res = run(cfg, ids)
        fl = [r.file_level for r in res]
        print(f"| {name} | {mean(e.at(5).precision for e in fl):.3f} | {mean(e.at(5).recall for e in fl):.3f} | "
              f"{mean(e.at(5).f1 for e in fl):.3f} | {mean(e.mrr for e in fl):.3f} | "
              f"{mean(r.function_level.at(5).f1 for r in res):.3f} | "
              + " | ".join(f"{e.at(5).f1:.2f}" for e in fl) + " |")

    print(f"\n## Errors of the proposed configuration ({split}, file level, k=5)\n")
    for r in run(base, ids):
        c = r.file_level.at(5)
        print(f"### {r.scenario_id}  F1@5 {c.f1:.3f}")
        files = list(dict.fromkeys(h.document.path for h in r.report.results))
        for f in c.fp:
            print(f"- FP rank {files.index(f) + 1}: {f}")
        for f in c.fn:
            print(f"- FN rank {files.index(f) + 1 if f in files else '>' + str(len(files))}: {f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
