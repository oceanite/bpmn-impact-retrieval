# Final evaluation on the frozen test set (S07-S10)

Run once on 2026-12-17 with `python experiments/test_final.py --latex`, configuration locked in
`config/default.yaml` (k1=0.5, b=1.0, migration path weight 0.5). The method was not changed afterwards.

## Frozen test set (S07, S08, S09, S10), k = 5

| Method | File P | File R | File F1 | File MRR | File FPR | Fn P | Fn R | Fn F1 | Fn MRR | Latency ms (median) |
|---|---|---|---|---|---|---|---|---|---|---|
| Keyword baseline | 0.400 | 0.357 | 0.369 | 0.455 | 0.0175 | 0.200 | 0.208 | 0.199 | 0.365 | 12.9 |
| TF-IDF baseline | 0.450 | 0.530 | 0.462 | 0.562 | 0.0161 | 0.200 | 0.250 | 0.216 | 0.337 | 17.5 |
| Okapi BM25 | 0.600 | 0.601 | 0.581 | 0.536 | 0.0116 | 0.450 | 0.438 | 0.429 | 0.411 | 2.3 |
| + field weights (BM25F) | 0.550 | 0.518 | 0.519 | 0.667 | 0.0131 | 0.500 | 0.469 | 0.468 | 0.419 | 3.9 |
| + migration path weight (proposed) | 0.550 | 0.607 | 0.549 | 0.562 | 0.0131 | 0.500 | 0.469 | 0.468 | 0.444 | 3.2 |
| proposed, query = whole new model | 0.300 | 0.274 | 0.278 | 0.453 | 0.0205 | 0.150 | 0.104 | 0.122 | 0.370 | 12.6 |

## File-level F1@5 / function-level F1@5 / file MRR per scenario

| Method | S07 | S08 | S09 | S10 |
|---|---|---|---|---|
| Keyword baseline | 0.250 / 0.250 / 0.25 | 0.727 / 0.545 / 1.00 | 0.000 / 0.000 / 0.07 | 0.500 / 0.000 / 0.50 |
| TF-IDF baseline | 0.500 / 0.500 / 0.50 | 0.727 / 0.364 / 1.00 | 0.286 / 0.000 / 0.25 | 0.333 / 0.000 / 0.50 |
| Okapi BM25 | 0.750 / 0.500 / 0.50 | 0.909 / 0.909 / 1.00 | 0.000 / 0.000 / 0.14 | 0.667 / 0.308 / 0.50 |
| + field weights (BM25F) | 0.500 / 0.500 / 1.00 | 0.909 / 0.909 / 1.00 | 0.000 / 0.000 / 0.17 | 0.667 / 0.462 / 0.50 |
| + migration path weight (proposed) | 0.500 / 0.500 / 0.50 | 0.909 / 0.909 / 1.00 | 0.286 / 0.000 / 0.25 | 0.500 / 0.462 / 0.50 |
| proposed, query = whole new model | 0.250 / 0.000 / 0.20 | 0.364 / 0.182 / 1.00 | 0.000 / 0.000 / 0.11 | 0.500 / 0.308 / 0.50 |

% test rows: method & file P & R & F1 & MRR & fn P & R & F1
Keyword baseline & 0.400 & 0.357 & 0.369 & 0.455 & 0.200 & 0.208 & 0.199 \\
TF-IDF baseline & 0.450 & 0.530 & 0.462 & 0.562 & 0.200 & 0.250 & 0.216 \\
Okapi BM25 & 0.600 & 0.601 & 0.581 & 0.536 & 0.450 & 0.438 & 0.429 \\
+ field weights (BM25F) & 0.550 & 0.518 & 0.519 & 0.667 & 0.500 & 0.469 & 0.468 \\
+ migration path weight (proposed) & 0.550 & 0.607 & 0.549 & 0.562 & 0.500 & 0.469 & 0.468 \\
proposed, query = whole new model & 0.300 & 0.274 & 0.278 & 0.453 & 0.150 & 0.104 & 0.122 \\
