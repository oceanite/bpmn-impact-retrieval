# S17: Record the supplier invoice in parallel with the goods receipts

- **Split:** struct (structural-coverage split, added 2026-12-17; answer key verified by the team against the code on 2026-12-17)
- **Structure:** AND-U (the changed task follows a parallel split directly; an activity,
  "Issue purchase order", separates that split from the exclusive "Request approved?" split)
- **Process:** Procure-to-Pay (`l2-procure-to-pay.bpmn`)
- **Change type:** add parallel split/join, rewire flows, task documentation
- **Source:** Simple-ERP `docs/bpmn/l2-procure-to-pay.bpmn` @ `c76a313`

## BPMN change

| Element | Change |
|---|---|
| `GW-P2P-FULFIL` Await goods and invoice (parallel split after "Issue purchase order") | added |
| `GW-P2P-FULFILLED` Goods and invoice in (parallel join before "Evaluate invoice") | added |
| `PUR-INV-001` Record supplier invoice | now on its own parallel branch; documentation added |
| `FLOW-P2P-008`, `FLOW-P2P-012` "Complete", `FLOW-P2P-013` | retargeted to the new gateways; `FLOW-P2P-008B`, `-008C`, `-013B` added |

## Business rationale

Suppliers often send the invoice before the last delivery. Today the invoice can only be entered
when the purchase order is fully `RECEIVED`, so invoices wait on desks. The invoice may now be
recorded once the order is issued; the three-way match still waits for all goods.

## Expected impact

- `finance/adapter/postgres/store.go` `CreateSupplierInvoice`: accept `ISSUED` and
  `PARTIALLY_RECEIVED` purchase orders, not only `RECEIVED`.
- `finance/adapter/postgres/store.go` `MatchSupplierInvoice`: refuse to match until the order is `RECEIVED` (the join).
- `finance-workspace.tsx` `FinanceWorkspace`: the purchase-order list for new invoices is no longer
  filtered to `RECEIVED`.
- `api/openapi.yaml`: supplier-invoice description.
- Test `TestP2PConsolidatedInvoiceExactMatchPartialPaymentCloseAndVoid` asserts that an early
  invoice is rejected ("early invoice accepted").

## Notes

- The current code is strictly sequential (invoice after full receipt), matching the old model.
