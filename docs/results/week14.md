# Week-14 analyses (dev set S01-S06, final configuration)

Configuration: `config/default.yaml` (k1=0.5, b=1.0, migration path weight 0.5).
Scripts: `python experiments/ablation.py --ref C`, `python experiments/synonyms_errors.py [dev|struct]`.
The frozen test set is not used.

## 1. Per-field ablation (remove one field, file level, k=5)

| Field removed | F1@5 | dF1@5 | MRR | Scenarios changed |
|---|---|---|---|---|
| none (proposed) | 0.750 | | 1.000 | |
| body | 0.622 | -0.127 | 0.875 | 3/6 |
| path | 0.713 | -0.037 | 1.000 | 1/6 |
| name | 0.713 | -0.037 | 1.000 | 1/6 |
| route | 0.713 | -0.037 | 1.000 | 1/6 |
| db_table | 0.722 | -0.028 | 1.000 | 1/6 |
| comment | 0.750 | 0 | 1.000 | 0/6 |
| config | 0.750 | 0 | 1.000 | 0/6 |
| test | 0.750 | 0 | 1.000 | 0/6 |
| all field weights 1 (plain BM25) | 0.685 | -0.065 | 1.000 | 2/6 |

The function body is the only field whose removal changes three scenarios; path, name, route
and db_table each matter in one scenario; comment, config and test do not change the top five.

## 2. Synonym dictionary

| Variant | dev F1@5 | struct F1@5 |
|---|---|---|
| dictionary off (proposed) | 0.750 | 0.483 |
| full dictionary | 0.750 | 0.483 |
| without review -> approve | 0.750 | 0.483 |

The mapping works (e.g. "bill" -> "invoic", "vendor" -> "supplier"), but with the final
configuration it changes no top-5 list in any of the 15 scenarios. The earlier S06 loss
(approve <-> review) occurred at the default parameters only. The dictionary stays off.

## 3. Error analysis (file level, k=5)

5 false positives and 11 false negatives over six scenarios.

| Scenario | F1@5 | False positives (rank) | False negatives (rank) |
|---|---|---|---|
| S01 | 0.889 | finance_test.go (4) | - |
| S02 | 0.769 | - | inventory http handler.go (7), domain/adjustment.go (6), reporting store.go (8) |
| S03 | 0.769 | - | openapi.yaml (7), sales application service.go (6), frontend operations/types.ts (19) |
| S04 | 0.571 | auth application lifecycle.go (3), lifecycle_test.go (4), action_token_test.go (5) | - |
| S05 | 0.667 | readiness_regression_test.go (4) | auth postgres lifecycle.go (6), lifecycle_test.go (8), platform/config/config.go (>52) |
| S06 | 0.833 | - | purchasing application service.go (8), finance_test.go (10) |

Patterns:
- **Near misses (9 of 11 false negatives):** ranks 6 to 10, so recall@10 is 0.955. These are
  layers of the same feature (HTTP handler, domain, application service, API spec) that share
  fewer change terms than the store or panel that ranks first.
- **Vocabulary mismatch (2 of 11):** `platform/config/config.go` (S05) and the front-end
  `types.ts` (S03) share almost no word with the change; config.go is not in the top 52.
- **Test files and sibling files (all 5 false positives):** four are test files that mention many
  process terms (integration tests, lifecycle tests); the fifth is a file of the same module
  (`auth/application/lifecycle.go` in S04). All are plausible candidates a developer would open.

## 4. Note on the ablation table (rows D-F)

The paper's earlier row E (ID-EN + synonyms, file F1@5 0.722, S06 loss through
review -> approve) does not reproduce with the current pipeline. Rerun on 2026-12-17:

| Row | P@5 | R@5 | F1@5 | fn F1@5 | fn F1@10 |
|---|---|---|---|---|---|
| C (final) | 0.833 | 0.756 | 0.750 | 0.538 | 0.618 |
| D. C + ID-EN | 0.833 | 0.756 | 0.750 | 0.538 | 0.618 |
| E. D + synonyms | 0.833 | 0.756 | 0.750 | 0.538 | 0.634 (S02 only) |
| F. E without review -> approve | 0.833 | 0.756 | 0.750 | 0.538 | 0.618 |

The preprocessing code is unchanged since the dictionaries were added, so the difference comes
from later pipeline changes (answer-key review, query roles); it was not traced further.
