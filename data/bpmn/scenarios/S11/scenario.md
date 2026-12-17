# S11: Record a reason code on adjustment movements

- **Split:** struct (structural-coverage split, added 2026-12-17; answer key verified by the team against the code on 2026-12-17)
- **Structure:** SKIP-U (update of the single-activity branch that the "Zero" path can skip)
- **Process:** Inventory Adjustment (`l2-inventory-adjustment.bpmn`)
- **Change type:** rename and document a task
- **Source:** Simple-ERP `docs/bpmn/l2-inventory-adjustment.bpmn` @ `c76a313`

## BPMN change

| Element | Change |
|---|---|
| `INV-ADJ-004` Post adjustment movement | renamed to "Post adjustment movement with reason code", documentation added |

`INV-ADJ-004` is the only activity on the "Non-zero" branch of `GW-INV-DIFFERENCE`; the sibling
branch "Zero" goes straight to the join, so the task can be skipped (SKIP case).

## Business rationale

Auditors cannot tell from the stock movement ledger why a quantity changed. Each adjustment gets a
reason code (damage, loss, count error) that is stored on the movement it posts.

## Expected impact

- `inventory/adapter/postgres/store.go` `CreateAdjustment`: stores the reason code on the adjustment.
- `inventory/adapter/postgres/store.go` `PostAdjustment`: writes the reason code into `stock_movements`.
- `inventory/adapter/postgres/store.go` `Movements`: returns the reason code.
- `inventory/application/service.go` `Movement` (new field) and `CreateAdjustment` (new parameter).
- `inventory/adapter/http/handler.go` `create`: decodes the reason code.
- `inventory-adjustment-panel.tsx` `InventoryAdjustmentPanel`: reason-code field in the create form.
- `inventory-workspace.tsx` `InventoryWorkspace`: shows the reason code in the movement table.
- `api/openapi.yaml`: adjustment create body and movement schema.
- Tests that call `CreateAdjustment` with the old signature:
  `TestInventoryApprovalRejectsChangedSnapshot`, `TestApprovedInventoryAdjustmentCanRecoverFromStaleSnapshot`.

## Notes

- The new column needs a new migration file; new files are not in the answer key.
