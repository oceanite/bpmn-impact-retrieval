# S18: Confirm and deliver an approved order in parallel

- **Split:** struct (structural-coverage split, added 2026-12-17; answer key verified by the team against the code on 2026-12-17)
- **Structure:** NP-AND-U (the parallel split follows the exclusive split "Order approved?"
  directly, the stacked XOR/AND case that needs an invisible non-prime task)
- **Process:** Order-to-Cash (`l2-order-to-cash.bpmn`)
- **Change type:** add parallel split/join, rewire and remove flows, task documentation
- **Source:** Simple-ERP `docs/bpmn/l2-order-to-cash.bpmn` @ `c76a313`

## BPMN change

| Element | Change |
|---|---|
| `GW-O2C-FULFIL` Fulfil approved order (parallel split on the "Approved" branch) | added |
| `GW-O2C-FULFILLED` Order confirmed and delivered (parallel join before "Generate sales invoice") | added |
| `SAL-SO-005` Confirm order to customer | now a parallel branch; documentation added |
| `FLOW-O2C-010` (confirm → delivery) | removed |
| `FLOW-O2C-008` "Approved", `FLOW-O2C-014` "Complete" | retargeted to the new gateways; `-008B`, `-008C`, `-010B`, `-014B` added |

## Business rationale

The confirmation is only a message to the customer; the warehouse should not wait for it. An
approved order may be delivered before it is confirmed, and invoicing waits for both.

## Expected impact

- `sales/adapter/postgres/store.go` `CreateDelivery`: drop the `confirmed_at` requirement.
- `sales/adapter/postgres/store.go` `TransitionOrder`: allow `confirm` also for
  `PARTIALLY_DELIVERED` and `DELIVERED` orders.
- `finance/adapter/postgres/store.go` `CreateSalesInvoice`: require a confirmed order (the join).
- `delivery-panel.tsx` `DeliveryPanel`: remove the "Sales order belum dikonfirmasi." check.
- `sales-order-panel.tsx` `SalesOrderPanel`: show the Confirm button for delivering/delivered orders.
- `api/openapi.yaml`: sales-order and delivery descriptions.
- Test `TestDeliveryRequiresOrderConfirmation` asserts the opposite and must change.
