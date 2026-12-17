# S13: No partial customer payments

- **Split:** struct (structural-coverage split, added 2026-12-17; answer key verified by the team against the code on 2026-12-17)
- **Structure:** REDO-D (the "Balance remains" loop back to "Await customer payment" is deleted)
- **Process:** Order-to-Cash (`l2-order-to-cash.bpmn`)
- **Change type:** remove a loop-back sequence flow, document a task
- **Source:** Simple-ERP `docs/bpmn/l2-order-to-cash.bpmn` @ `c76a313`

## BPMN change

| Element | Change |
|---|---|
| `FLOW-O2C-019` "Balance remains" (`GW-O2C-PAID` → `GW-O2C-PAY-MERGE`) | removed |
| `GW-O2C-PAID` Invoice fully paid? | default flow removed |
| `SAL-PAY-001` Record customer payment | documentation added |

## Business rationale

Tracking many partial customer payments per invoice costs collection effort. A customer payment
must now settle the full outstanding amount, so the payment loop is no longer needed.

## Expected impact

- `finance/adapter/postgres/store.go` `CreateCustomerPayment`: allocations must equal the invoice
  outstanding; only `POSTED` invoices can be paid.
- `finance/adapter/postgres/store.go` `PostCustomerPayment`: rejects amounts below the outstanding;
  the invoice always becomes `PAID` (no `PARTIALLY_PAID`).
- `finance/adapter/postgres/store.go` `VoidCustomerPayment`: a voided payment returns the invoice to
  `POSTED` (no `PARTIALLY_PAID` branch).
- `finance-workspace.tsx` `FinancePanel`: the customer payment amount is the outstanding amount.
- `api/openapi.yaml`: customer payment description.
- Test: `TestO2CConsolidatedInvoicePartialPaymentCompletionAndVoid` posts a partial payment.

## Notes

- Supplier payments (P2P) keep partial payments, so `finance/domain` `ValidatePayment` (shared) and
  the `PARTIALLY_PAID` invoice status stay.
