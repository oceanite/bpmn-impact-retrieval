# S20: Separate stock increase and write-off movements

- **Split:** struct (structural-coverage split, added 2026-12-17; answer key verified by the team against the code on 2026-12-17)
- **Structure:** NP-OR-I / NP-OR-U (an inclusive split whose only predecessor is the exclusive split
  "Quantity difference?", so an invisible non-prime task connects XOR and OR)
- **Process:** Inventory adjustment (`l2-inventory-adjustment.bpmn`)
- **Change type:** add inclusive split/join and a task, rename and document a task, rewire flows
- **Source:** Simple-ERP `docs/bpmn/l2-inventory-adjustment.bpmn` @ `c76a313`

## BPMN change

| Element | Change |
|---|---|
| `GW-INV-DIRECTION` Difference direction? (inclusive split on the "Non-zero" branch) | added, with documentation |
| `GW-INV-DIRECTION-MERGE` Movements posted (inclusive join) | added |
| `INV-ADJ-004` Post adjustment movement | renamed "Post stock increase movement", documented (branch "Increase", `increaseLines > 0`) |
| `INV-ADJ-006` Post stock write-off movement (serviceTask) | added, with documentation (branch "Write-off", `decreaseLines > 0`) |
| `FLOW-INV-007`, `FLOW-INV-009` | retargeted to the new gateways; `-007A`, `-007B`, `-009B`, `-009C` added |

## Business rationale

Today every counted difference is posted as one movement type, `STOCK_ADJUSTMENT`, with a signed
quantity. Finance wants gains and losses apart: lines above the snapshot become `STOCK_INCREASE`,
lines below become `STOCK_WRITE_OFF`. One adjustment can contain both.

## Expected impact

- `inventory/adapter/postgres/store.go` `PostAdjustment`: choose the movement type per line by the
  sign of the difference and write the audit entry of the new task.
- `inventory/adapter/postgres/store.go` `ReverseAdjustment`: reverse each movement with the matching
  reversal type instead of `STOCK_ADJUSTMENT_REVERSAL`.
- `frontend/features/inventory/inventory-workspace.tsx` `InventoryWorkspace`: the movement list
  ("Jenis" column) shows the two new types.
- `api/openapi.yaml`: movement ledger (`/inventory/movements`) documents the new types.

## Notes

- The `movement_type` check constraint is in migration 000005; the change needs a new migration,
  which is a new file and not in the answer key.
- No existing test asserts the movement type of an adjustment; a new test is a new file or case.
