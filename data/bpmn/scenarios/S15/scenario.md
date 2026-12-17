# S15: Partial delivery only for orders with an accepted backorder

- **Split:** struct (structural-coverage split, added 2026-12-17; answer key verified by the team against the code on 2026-12-17)
- **Structure:** NFC-U (the later choice depends on an earlier one); the changed flow is also the
  loop-back path of partial deliveries (REDO-U)
- **Process:** Order-to-Cash (`l2-order-to-cash.bpmn`)
- **Change type:** flow condition and name, gateway documentation
- **Source:** Simple-ERP `docs/bpmn/l2-order-to-cash.bpmn` @ `c76a313` **with the S07 change applied**
  (old.bpmn = S07 new.bpmn), because the earlier choice `backorderAccepted` is introduced by S07

## BPMN change

| Element | Change |
|---|---|
| `FLOW-O2C-013` "Remaining quantity" (`GW-O2C-DELIVERED` → `GW-O2C-DELIVERY-MERGE`) | renamed to "Remaining quantity, backorder accepted"; condition `allGoodsDelivered = false and backorderAccepted = true` added |
| `GW-O2C-DELIVERED` All goods delivered? | documentation added |

`GW-O2C-STOCK` (earlier in the process, S07) already tests `backorderAccepted`, so the choice at
`GW-O2C-DELIVERED` depends on the choice made at the stock check: a non-free choice.

## Business rationale

Partial deliveries cost an extra trip and an extra invoice. They are allowed only when the
customer accepted a backorder; any other order must be delivered in full in one delivery.

## Expected impact

- `sales/adapter/postgres/store.go` `CreateDelivery`: rejects a delivery that leaves quantity open
  unless the order has an accepted backorder.
- `sales/adapter/postgres/store.go` `TransitionOrder`: the `submit` case stores whether the customer
  accepted a backorder (overlaps with S07).
- `sales/adapter/postgres/store.go` `GetOrder` and `sales/application/service.go` `OrderDetail`:
  return the backorder flag.
- `delivery-panel.tsx` `DeliveryPanel`: delivery quantities default to and must equal the open
  quantity unless the order is backordered.
- `sales-order-panel.tsx` `SalesOrderPanel`: lets the operator record the customer's backorder
  acceptance (overlaps with S07).
- `operations/types.ts` `WorkflowDocumentDetail`: backorder flag.
- `api/openapi.yaml`: sales-order and delivery descriptions.
- Test: `TestConcurrentDeliveriesCannotOversell` creates two partial deliveries for an order
  without a backorder.

## Notes

- The code base at `c76a313` does not implement S07, so the backorder flag itself is part of this
  key (the overlapping rows above). The team should decide whether to keep them.
