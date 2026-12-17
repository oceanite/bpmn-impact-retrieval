# Evidence for the "This work" row of the research-gap table

A check mark in the "This work" row means: **at least one scenario carries that structural
category according to the automatic classifier, the scenario has an answer key, and its
results are reported.** Every step can be re-run.

| Step | Evidence | Command |
|---|---|---|
| Classification rules | `src/impact_retrieval/bpmn/structure.py` (rules in the module docstring) | read |
| Classifier correct per category | unit tests with small models for SEQ, XOR, AND, OR, NFC, SKIP, REDO, SWI, NP | `pytest tests/test_structure.py` |
| Labels come from the classifier | label per scenario, coverage matrix, the row of check marks | `python experiments/coverage.py --latex` |
| Real BPMN changes | `data/bpmn/scenarios/<ID>/old.bpmn`, `new.bpmn`, rebuilt from Simple-ERP | `python experiments/build_scenarios.py` |
| Grounded code impact | `scenario.md` per scenario (rationale, expected impact, code references) | read |
| Measured results | per-scenario F1@5 on the structural-coverage set | `python experiments/stages.py --latex` |
| **Answer key reviewed independently** | `answer_key_review.csv`, agreement report | `python experiments/verify_answer_key.py agree` |

## Answer-key review (S11-S20)

1. `python experiments/verify_answer_key.py form` writes `answer_key_review.csv`
   (already generated: 62 rows for S11-S20). Do not overwrite a filled-in form.
2. Two team members review **independently**, each in a copy of the file or one after the other
   without reading the other's column:
   - open the scenario's `scenario.md`, the old/new BPMN and the referenced code;
   - write `keep` or `drop` in your column (`reviewer_a` or `reviewer_b`);
   - a missing entry: add a row with `scenario_id`, `file_path`, `function`, leave `in_key`
     empty and write `keep`; the other reviewer judges that row too;
   - use `note` for the reason of a `drop` or an addition.
3. `python experiments/verify_answer_key.py agree` prints percent agreement and Cohen's kappa
   per scenario and overall, the disagreements and the proposed additions.
4. Discuss each disagreement, write the decision in `final`, then update
   `data/ground_truth/ground_truth.csv` and re-run `experiments/stages.py`.
5. Report in the paper: number of rows reviewed, percent agreement, kappa, number of rows
   changed. Then remove "still under review" (three places).

**Reading kappa.** Most answer-key rows are expected to be kept. When one decision dominates,
kappa can be low or even 0 although the reviewers agree on almost every row (the kappa
paradox). Report percent agreement first and kappa next to it, and list the disagreements.
