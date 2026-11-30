# R1-AFV-001 — Architectural Falsification and Validation

Status: approved engineering direction; incremental sandbox implementation.

## Best Foot Forward

Preserve RailOne's purpose rather than its existing code. Challenge assumptions,
prefer simpler validated controls, and compare against direct integrations and
existing financial infrastructure. No silent change to protocol semantics.
Keep AviaOS separate, Garmot independent, and regulated institutions responsible
for custody and settlement. Sandbox tests are not live certification.

The strict v0.18 P2P authority format is v4 (beneficiary verification before
ETK-S; ETK-R binds the exact ETK-S; UTT then ExecutionPlan then RTT).
ADR-022 is historical receiver-first v2, not an implementation target.

## Falsification register

Each work item needs a hypothesis, a falsifying experiment, a recorded baseline,
actual evidence, a disposition and an independently reproducible acceptance gate.
Do not label a test passed if the required environment was skipped.

| ID | Hypothesis to challenge | Evidence required | Status |
|---|---|---|---|
| AFV-001 | Bilateral acceptance is commercially appropriate | Offline recipients, mandate scope and revocation races, completion and abandonment measurements | Open |
| AFV-002 | No duplicate external economic effect | False no-effect evidence, delayed effect, retries across routes, provider idempotency | Open |
| AFV-003 | Compromised institutions remain contained | Legitimately signed false assertions, scoped credentials, independent evidence | Open |
| AFV-004 | Partial cross-border effects are manageable | Debit/FX/credit divergence, compensation, liability and finality rules | Open |
| AFV-005 | Routing data remains valid until dispatch | Expiry at RTT and admission, stale/fabricated liquidity, FX validity | Partial: route expiry locally tested |
| AFV-006 | Identity continuity is safe | Revocation, recovery, linking, identity correlation and account closure | Open |
| AFV-007 | Independent adapters interoperate | Independent implementations, negative conformance, version pinning | Open |
| AFV-008 | Failure is contained | Multi-process crash, failover, partition, signer outage, recovery | Open |
| AFV-009 | Institutional data remains isolated | Separate DB roles and services, cross-institution denial and metadata leakage | Open |
| AFV-010 | RailOne provides measurable net value | Matched direct vs orchestrated route benchmark, costs, completion, latency, reconciliation effort | Open |
| AFV-011 | Regulatory and contractual boundaries are valid | Jurisdiction-specific counsel and institutional approval | Open |
| AFV-012 | Results reproduce independently | External engineering reproduction and challenge | Open |

## AFV-005 / first increment

Hypothesis: a route selected while its telemetry is current cannot be used to
create or admit new execution after that telemetry expires.

Counterexample: planning checks telemetry freshness but the original RTT
selection used only remaining route IDs and affordability; the institutional
snapshot checked historical route consistency, not current telemetry validity.

Correction: use the signed route's whole UTC second validity window,
`observed <= now < expires`, at RTT selection and institutional snapshot loading.
Choose the first remaining affordable current route in the existing rank order.
Do not mint an RTT if no affordable current route exists. No new route, fee,
UTT, retry budget, schema, signing format or scoring algorithm is introduced.
If a created RTT has gone stale, deny institutional dispatch before provider
endpoint resolution or reservation. Do not release any economic hold based on
telemetry expiry. Recovery and reconciliation remain governed by existing fences.

Whole-second expiry is deliberately conservative for subsecond timestamps so
in-memory and persisted/signed representations agree at expiry. Ranking and
original decision evidence retain their existing precision. A stale plan may
require a separately designed safe refresh/termination workflow; this patch
intentionally adds neither an automatic replan nor a reauthorization shortcut.

Local tests: `python -m unittest -v tests.test_afv_route_freshness`.
Full gate: `python run_tests.py` with all required live PostgreSQL tests enabled
against a disposable database only. Add true external institution tests later.

Limitations: the new institutional dispatch regression uses scripted SQL and
existing signed fixtures, not a live provider. Fresh telemetry does not prove
liquidity or reserve funds; the external evidence trust boundary remains open.
The simulation-only direct adapter path is not newly guarded at dispatch by
this increment. Admission uses the supplied trusted dispatch timestamp; real
multi-process timing and reservation-to-provider delay need further validation.

## R1-IOS-002 dependency

Proceed only from the verified R1-IOS-001 identity-onboarding branch, including
migration 0021. Do not recreate identity primitives or allocate the next SQL
migration from an earlier source snapshot. Identity verification is not network
admission; design admission around explicit capability scope, institution
status, adapter version, jurisdiction/currency/role, expiry and revocation.
Keep reconciliation possible for previously dispatched attempts after admission
revocation, without permitting new unauthorized economic effects.
