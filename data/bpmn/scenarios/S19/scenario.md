# S19: Quality inspection on goods receipt (accepted and/or rejected quantity)

- **Split:** struct (structural-coverage split, added 2026-12-17; answer key verified by the team against the code on 2026-12-17)
- **Structure:** OR-I (a task inserted right after an inclusive split; the activity "Receive goods"
  separates that split from the nearest exclusive split, so it is a plain OR, not NP-OR)
- **Process:** Procure-to-Pay (`l2-procure-to-pay.bpmn`)
- **Change type:** add inclusive split/join and a task, rename a task, rewire flows
- **Source:** Simple-ERP `docs/bpmn/l2-procure-to-pay.bpmn` @ `c76a313`

## BPMN change

| Element | Change |
|---|---|
| `GW-P2P-INSPECTED` Inspection result? (inclusive split after "Receive goods") | added, with documentation |
| `GW-P2P-INSPECT-MERGE` Inspection handled (inclusive join before "All goods received?") | added |
| `PUR-GR-002` Post goods receipt and stock | renamed "Post accepted quantity to stock" (branch "Accepted quantity", `acceptedQuantity > 0`) |
| `PUR-GR-003` Return rejected quantity to supplier (userTask) | added, with documentation (branch "Rejected quantity", `rejectedQuantity > 0`) |
| `FLOW-P2P-009`, `FLOW-P2P-010` | retargeted to the new gateways; `-009A`, `-009B`, `-010A`, `-010B` added |

## Business rationale

Damaged or wrong goods are today either posted to stock or not received at all. Each receipt line
now records accepted and rejected quantity; only the accepted part goes to stock, the rejected
part is returned and stays open on the purchase order. A receipt can have both.

## Expected impact

- `purchasing/application/service.go` `ReceiptLineInput`: rejected quantity (and reason).
- `purchasing/adapter/postgres/store.go` `CreateReceipt`: store accepted and rejected quantity.
- `purchasing/adapter/postgres/store.go` `PostReceipt`: post only accepted quantity to stock and
  `received_quantity`; record the return.
- `purchasing/adapter/postgres/store.go` `ReverseReceipt`: reverse only the accepted part.
- `goods-receipt-panel.tsx` `GoodsReceiptPanel`: input for rejected quantity.
- `api/openapi.yaml`: goods-receipt line schema.
- Test `TestP2PPartialReceiptPostsImmutableSourceLinkedLedger`: receipt posting and ledger.

## Notes

- Simple-ERP has no rejection or return concept; the inclusive gateway is part of the change.
- A new migration for the rejected-quantity column is a new file and not in the answer key.
