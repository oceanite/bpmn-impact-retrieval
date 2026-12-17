"""Independent review of the answer key by two team members, with inter-rater agreement.

Step 1 - make the review form (one row per answer-key entry of the chosen split):

    python experiments/verify_answer_key.py form [--split struct] [--out PATH] [--force]

Each reviewer fills in their own column on their own, without looking at the other:
    reviewer_a / reviewer_b : keep | drop   (leave empty if not judged yet)
A reviewer who finds a missing entry adds a new row (scenario_id, file_path, function) with
"keep" in their column; the other reviewer must judge that row too. `note` is free text.

Step 2 - measure agreement and list what needs a discussion:

    python experiments/verify_answer_key.py agree [--form PATH]

Prints percent agreement and Cohen's kappa per scenario and overall (rows judged by both
reviewers only), the disagreements, the pending rows and the proposed additions. After the
discussion, write the agreed decision into `final` and update ground_truth.csv by hand.
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from impact_retrieval.config import resolve_path  # noqa: E402
from impact_retrieval.evaluation import load_ground_truth, split_scenarios  # noqa: E402
from impact_retrieval.evaluation.agreement import cohen_kappa, percent_agreement  # noqa: E402
from impact_retrieval.pipeline import ImpactPipeline  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FORM = ROOT / "docs" / "verification" / "answer_key_review.csv"
FIELDS = ["scenario_id", "file_path", "function", "in_key", "reviewer_a", "reviewer_b", "final", "note"]
DECISIONS = {"keep", "drop"}


def make_form(split: str, out: Path, force: bool) -> int:
    if out.exists() and not force:
        print(f"{out} exists; use --force to overwrite (filled-in decisions would be lost)")
        return 1
    pipe = ImpactPipeline()
    truth = load_ground_truth(resolve_path(pipe.cfg, "ground_truth"))
    ids = split_scenarios(pipe, split)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        n = 0
        for s in ids:
            for r in truth.get(s, []):
                w.writerow({"scenario_id": s, "file_path": r.file_path, "function": r.function, "in_key": "yes"})
                n += 1
    print(f"wrote {n} rows for {len(ids)} scenarios ({split}) to {out}")
    return 0


def read_form(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as fh:
        rows = [{k: (v or "").strip() for k, v in r.items()} for r in csv.DictReader(fh)]
    bad = [r for r in rows for col in ("reviewer_a", "reviewer_b")
           if r.get(col) and r[col].lower() not in DECISIONS]
    if bad:
        raise ValueError(f"decisions must be keep or drop; check rows like {bad[0]}")
    return rows


def agree(path: Path) -> int:
    rows = read_form(path)
    both = [r for r in rows if r["reviewer_a"] and r["reviewer_b"]]
    pending = [r for r in rows if not (r["reviewer_a"] and r["reviewer_b"])]
    by_scn: dict[str, list[dict]] = defaultdict(list)
    for r in both:
        by_scn[r["scenario_id"]].append(r)

    def stats(rs: list[dict]) -> str:
        a = [r["reviewer_a"].lower() for r in rs]
        b = [r["reviewer_b"].lower() for r in rs]
        return f"{len(rs)} | {percent_agreement(a, b):.3f} | {cohen_kappa(a, b):.3f}"

    print(f"## Agreement ({path.name})\n")
    print("| Scenario | Rows judged by both | Percent agreement | Cohen's kappa |")
    print("|---|---|---|---|")
    for s in sorted(by_scn):
        print(f"| {s} | {stats(by_scn[s])} |")
    if both:
        print(f"| **All** | {stats(both)} |")
    else:
        print("| **All** | 0 | - | - |")

    dis = [r for r in both if r["reviewer_a"].lower() != r["reviewer_b"].lower()]
    print(f"\n## Disagreements to discuss ({len(dis)})\n")
    for r in dis:
        print(f"- {r['scenario_id']} {r['file_path']} {r['function'] or '(file)'}: "
              f"A={r['reviewer_a']}, B={r['reviewer_b']}")
    added = [r for r in rows if r.get("in_key", "").lower() != "yes"]
    print(f"\n## Proposed additions ({len(added)})\n")
    for r in added:
        print(f"- {r['scenario_id']} {r['file_path']} {r['function'] or '(file)'}: "
              f"A={r['reviewer_a'] or '?'}, B={r['reviewer_b'] or '?'}")
    print(f"\nPending (not judged by both): {len(pending)} rows")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("form", help="write the review form")
    f.add_argument("--split", default="struct")
    f.add_argument("--out", type=Path, default=DEFAULT_FORM)
    f.add_argument("--force", action="store_true")
    g = sub.add_parser("agree", help="compute agreement from a filled-in form")
    g.add_argument("--form", type=Path, default=DEFAULT_FORM)
    args = ap.parse_args()
    return make_form(args.split, args.out, args.force) if args.cmd == "form" else agree(args.form)


if __name__ == "__main__":
    raise SystemExit(main())
