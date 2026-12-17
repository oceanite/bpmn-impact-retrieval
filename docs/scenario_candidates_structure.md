# Candidate scenarios for uncovered structural change categories

Goal: fill the empty cells of the "This work" row in the research-gap table (Table 1 of the
paper). Today the evaluated set covers SEQ-I/U/D, XOR-U/D and REDO-U (S01-S10).

Status: C2, C3, C6, C4, C10 are built as S11-S15; SWI, AND, NP-AND and OR as S16-S19, NP-OR as S20 (split `struct`, answer key verified
by the team on 2026-12-17). The rest are **proposals only**. For each one the
team must (1) edit a copy of the Simple-ERP model, (2) verify the answer key in the code, and
(3) put the new scenarios in a **new split** (S07-S10 is frozen). The structure label of every
new scenario is checked automatically with `impact_retrieval.bpmn.structure.classify_changes`;
if the label differs from the one below, fix the model, not the label.

Gateway ids refer to `data/target_repo/docs/bpmn/l2-*.bpmn` @ `c76a313`. The file lists under
"Likely impact" are starting points found by searching the code; they are **not** an answer key.

## Where each category can come from

| Category | Simple-ERP model has it? | Source of candidates |
|---|---|---|
| XOR-I | yes (XOR everywhere) | C4, C5 |
| SKIP-I/U/D | yes: `GW-INV-DIFFERENCE` has an empty "Zero" branch | C1, C2, C3 |
| REDO-I/D | yes: loops in O2C and P2P ("Balance remains", "Remaining quantity", "Revise quantity") | C6, C7, C8 |
| SWI | no natural case; one weak candidate | C9 |
| NFC | yes, on top of S07 (`backorderAccepted`) | C10 |
| AND, OR, NP-AND, NP-OR | **no** (all 111 gateways are exclusive) | C11, C12 need a re-modelled process |

## Candidates

### C1 SKIP-I: auto-approve small inventory adjustments
- **Process:** Inventory Adjustment. Add an XOR split/join around the review/approval task with an
  empty branch "Below threshold" (condition e.g. `abs(differenceQuantity) <= autoApproveLimit`).
- **Rationale:** small corrections do not need a second person.
- **Likely impact:** `inventory/domain/adjustment.go` (`Approve` enforces maker-checker),
  `inventory/application/service.go`, `inventory/adapter/http/handler.go`, config for the limit,
  `frontend/app/inventory/[section]/page.tsx`, `api/openapi.yaml`, `adjustment_test.go`.
- **Note:** the change is mostly flows plus two unnamed gateways; the query relies on the new flow
  name and condition (the `condition` role added in this branch).

### C2 SKIP-U: post adjustment movement with a reason code
- **Process:** Inventory Adjustment, task "Post adjustment movement" (single-activity branch of
  `GW-INV-DIFFERENCE`, sibling branch "Zero" is empty, so the task can be skipped).
- **Change:** rename/document the task, e.g. "Post adjustment movement with reason code".
- **Likely impact:** inventory store (movement insert), migration for the reason column, handler,
  frontend form, OpenAPI schema, tests.

### C3 SKIP-D: always record a movement, also for zero difference
- **Process:** Inventory Adjustment. Remove the empty "Zero" flow of `GW-INV-DIFFERENCE`.
- **Rationale:** auditors want a movement record for every counted item.
- **Likely impact:** the code path that skips the movement when the difference is 0 (inventory
  service/store), reporting queries over movements, tests.

### C4 XOR-I: notify the customer when an order is rejected
- **Process:** Order-to-Cash, "Rejected" branch of `GW-O2C-APPROVED`: insert "Notify customer of
  rejection" before "Order rejected".
- **Likely impact:** `sales/domain/sales_order.go` (`Reject` already stores a reason),
  sales service/handler, notification component (new file, not in the key), frontend sales page.

### C5 XOR-I: notify the requester when a purchase request is rejected
- **Process:** Procure-to-Pay, "Rejected" branch of `GW-P2P-APPROVED`: insert "Notify requester of
  rejection".
- **Likely impact:** `purchasing/domain/purchase_request.go` (`Reject`), purchasing service/handler,
  frontend purchasing page, tests.

### C6 REDO-D: no partial customer payments
- **Process:** Order-to-Cash, remove the loop-back flow "Balance remains" of `GW-O2C-PAID`
  (invoice must be paid in full).
- **Likely impact:** `finance/adapter/postgres/store.go` `PostCustomerPayment` (sets
  `PARTIALLY_PAID`, `remaining := outstanding - amount`), `finance/domain` `ValidatePayment`,
  finance service/handler, frontend finance workspace, OpenAPI, `finance_test.go`.
- **Variant:** the same on P2P (`GW-P2P-PAID`, supplier payments) gives a second REDO-D case.

### C7 REDO-I: revise and resubmit a rejected inventory adjustment
- **Process:** Inventory Adjustment, "Rejected" branch of `GW-INV-APPROVED`: insert "Revise
  adjustment" and a flow back to the submit step (a new loop).
- **Likely impact:** `inventory/domain/adjustment.go` has no `REJECTED` status or reject
  transition today, so this adds one (domain, service, store, handler, migration, frontend,
  tests). Large answer key; check with the team whether that is acceptable.

### C8 REDO-D: goods must be received in one receipt
- **Process:** Procure-to-Pay, remove the loop-back flow "Remaining quantity" of `GW-P2P-RECEIVED`.
- **Likely impact:** goods-receipt validation in purchasing/inventory (quantity must equal the
  ordered quantity), PO status `PARTIALLY_RECEIVED` handling, frontend receipt form, tests.

### C9 SWI (weak): finalize rejected adjustments too
- **Process:** Inventory Adjustment, add a flow from the "Rejected" branch of `GW-INV-APPROVED`
  to the join "Finalize adjustment" that closes the "Approved" branch.
- **Caveat:** this is a cross-branch flow by graph, but the business case is thin. Use only if the
  team finds a real reason in the code; otherwise SWI stays unchecked.

### C10 NFC: partial delivery only if the customer accepted a backorder
- **Process:** Order-to-Cash, on top of the S07 new model (where `GW-O2C-STOCK` tests
  `backorderAccepted`). Change the condition of "Remaining quantity" of `GW-O2C-DELIVERED` to
  `backorderAccepted = true`: the later choice depends on the earlier one.
- **Likely impact:** delivery creation/validation in sales (allow a partial delivery only for
  backordered orders), sales order fields, frontend delivery page, tests.
- **Note:** the classifier labels this NFC because both gateways test `backorderAccepted`.

### C11-C12 AND / OR / NP: need a re-modelled process
- **AND:** after order approval, "Confirm order to customer" and stock reservation could be
  modelled as parallel, **only if** the code does not enforce an order between them. Check
  `sales/domain/sales_order.go` `Approve(actor, stockAvailable)` first.
- **OR:** notifications after approval (e-mail and/or in-app) as an inclusive gateway, only if a
  notification feature is added to the code.
- **NP-AND / NP-OR:** one of the above placed inside a branch of an existing XOR.
- These change the model's control flow without a code change of their own, so each scenario
  must still carry a real business change (insert/update/delete of a task in the branch).

## Suggested order

1. C2, C3, C6 (SKIP-U, SKIP-D, REDO-D): existing structure, small and clear answer keys.
2. C4 or C5 (XOR-I), C1 (SKIP-I), C10 (NFC).
3. C7 (REDO-I) if the larger key is acceptable; C9 only with a real reason.
4. C11-C12 after the team agrees to re-model a process.

With 1-2 done, the "This work" row gains SKIP (and REDO-D/XOR-I strengthen existing cells);
with step 2 it gains NFC.
