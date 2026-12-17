# S16: Invitation for a registered e-mail becomes a password reset

- **Split:** struct (structural-coverage split, added 2026-12-17; answer key verified by the team against the code on 2026-12-17)
- **Structure:** SWI-I (a new path from a split in the invitation branch to a merge in the
  password-reset branch of `GW-AUTH-REQUEST-TYPE`)
- **Process:** Access lifecycle (`l2-access-lifecycle.bpmn`)
- **Change type:** add gateways and flows, rewire flows
- **Source:** Simple-ERP `docs/bpmn/l2-access-lifecycle.bpmn` @ `c76a313`

## BPMN change

| Element | Change |
|---|---|
| `GW-AUTH-USER-EXISTS` Email already registered? (XOR split, after "Create user invitation") | added, with documentation |
| `GW-AUTH-RESET-MERGE` Prepare password reset (XOR merge, before "Generate password reset token") | added |
| `FLOW-AUTH-015` "Already registered" (`userExists = true`) | added: `GW-AUTH-USER-EXISTS` → `GW-AUTH-RESET-MERGE` (the switch) |
| `FLOW-AUTH-004A` "New user" (`userExists = false`) | added: `GW-AUTH-USER-EXISTS` → `AUTH-USR-002` |
| `FLOW-AUTH-004`, `FLOW-AUTH-009` | retargeted to the new gateways; `FLOW-AUTH-009A` added |

## Business rationale

Inviting an address that already has an account currently fails on the unique e-mail. The admin
should not have to start over: the existing user receives a password reset instead.

## Expected impact

- `auth/application/lifecycle.go` `Invite`: look up the e-mail; for an existing user issue a
  password-reset token (as `RequestReset` does) instead of an invitation.
- `auth/adapter/postgres/lifecycle.go` `Invite`: return the existing user instead of failing on insert.
- `auth/adapter/http/lifecycle.go` `invite`: response says which token kind was issued.
- `users-panel.tsx` `UsersPanel`: shows a reset link instead of an invitation link.
- `api/openapi.yaml`: invitation response.

## Notes

- A store method to find a user by e-mail would be new code and is not in the answer key.
