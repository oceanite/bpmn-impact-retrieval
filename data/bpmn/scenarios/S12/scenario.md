# S12: Record a movement for every counted line, also with zero difference

- **Split:** struct (structural-coverage split, added 2026-12-17; answer key verified by the team against the code on 2026-12-17)
- **Structure:** SKIP-D (the empty "Zero" path that skipped the movement task is deleted)
- **Process:** Inventory Adjustment (`l2-inventory-adjustment.bpmn`)
- **Change type:** remove a sequence flow, rename/relabel gateway and flow, document a task
- **Source:** Simple-ERP `docs/bpmn/l2-inventory-adjustment.bpmn` @ `c76a313`

## BPMN change

| Element | Change |
|---|---|
| `FLOW-INV-008` "Zero" (`GW-INV-DIFFERENCE` → `GW-INV-COMPLETE-MERGE`) | removed |
| `GW-INV-DIFFERENCE` Quantity difference? | renamed to "Count recorded", default flow removed |
| `FLOW-INV-007` "Non-zero" (`differenceQuantity != 0`) | renamed to "Counted", condition removed |
| `INV-ADJ-004` Post adjustment movement | documentation added |

## Business rationale

A count that matches the book quantity leaves no trace in the movement ledger, so auditors cannot
prove that the item was counted. Every counted line now posts a movement, also with a zero quantity.

## Expected impact

- `inventory/adapter/postgres/store.go` `PostAdjustment`: drops the `if delta == 0 { continue }` skip.
- `inventory/adapter/postgres/store.go` `ReverseAdjustment`: reversing a zero movement must not
  insert another zero row (or must be allowed to).

## Notes

- `stock_movements.quantity` has `CHECK(quantity<>0)` in `000005_operations.up.sql`; relaxing it
  needs a new migration file, which is not in the answer key (no scenario lists migrations).
- Small answer key (two functions in one file): a hard case for precision at k = 5.
