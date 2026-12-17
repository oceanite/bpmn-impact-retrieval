# S14: Notify the customer when a sales order is rejected

- **Split:** struct (structural-coverage split, added 2026-12-17; answer key verified by the team against the code on 2026-12-17)
- **Structure:** XOR-I (a task is inserted right after the exclusive split, on the "Rejected" branch)
- **Process:** Order-to-Cash (`l2-order-to-cash.bpmn`)
- **Change type:** add task and message flow, rewire flow
- **Source:** Simple-ERP `docs/bpmn/l2-order-to-cash.bpmn` @ `c76a313`

## BPMN change

| Element | Change |
|---|---|
| `SAL-SO-007` Send order rejection notice (serviceTask, System lane) | added, with documentation |
| `MSG-O2C-006` Order rejection notice (message flow to Customer) | added |
| `FLOW-O2C-009` "Rejected" | retargeted: `O2C-END-REJECTED` → `SAL-SO-007` |
| `FLOW-O2C-009A` | added: `SAL-SO-007` → `O2C-END-REJECTED` |

## Business rationale

A rejected sales order today ends silently; the customer only learns about it by asking. The
rejection reason is now sent to the customer, and the order records that the customer was notified.

## Expected impact

- `sales/adapter/postgres/store.go` `TransitionOrder`: the `reject` case records the notice (notified time).
- `sales/adapter/postgres/store.go` `GetOrder`: returns the rejection reason and the notified flag.
- `sales/application/service.go` `OrderDetail`: new fields.
- `sales-order-panel.tsx` `SalesOrderPanel`: shows the reason and the notice state of a rejected order.
- `operations/types.ts` `WorkflowDocumentDetail`: new fields.
- `api/openapi.yaml`: sales-order detail schema.

## Notes

- Simple-ERP has no outbound mail component; the sender itself would be a new file and is not in
  the answer key. The pattern mirrors the existing confirmation message (`SAL-SO-005`, `confirmed_at`).
