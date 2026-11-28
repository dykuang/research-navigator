# v0.7 Research Evolution contract (development)

Conversation remains the primary interaction. The canvas is a derived, permission-aware projection. Scientific state remains in research/state and existing interview/context authorities remain unchanged.

## Boundaries

- A scratchpad is private project-local working material, not evidence, a task queue, or a confirmed decision. Drafts may be edited or discarded; promotion creates a new unverified canonical candidate with an audit event. Never physically delete canonical history.
- Checkpoints are explicit, immutable-by-application historical records of canonical state, interview and context at a committed revision. A SHA-256 detects accidental changes, not malicious tampering. A checkpoint is NOT a backup of code, experimental files or external data, and cannot restore old JSON over current truth.
- Semantic fallback means a new candidate or compensating decision based on selected historical information. Crash recovery (migrate_state recover) is a distinct mechanism. Do not equate a research branch with a Git branch.
- Diff is read-only and compares stable IDs, exact recorded fields and relationships; it must not infer scientific validity, historical context missing from recorded state, or a causal relationship from adjacency. Impact previews are proposals to review, never proof that every dependent is invalid.
- A revised question/hypothesis, fork or recombination must have explicit source versions and declared scope. New candidates must not inherit evidence status, observations, approved milestones, approvals or execution authorization. Shared resources remain references, not duplicated measurements.
- Existing archive/revival gates remain; borrowing a component is not reactivating a failed route. Any new positive candidate derived from archived work requires scoped human review and existing approval boundaries.
- Focus and layout are presentation metadata; switching a focus never changes scientific truth. A new session must explicitly activate the Skill, recover the project root and inspect stored records. No transcript import or background polling.
- Actor/confirmation flags are audit assertions, not identity authentication. Preserve terminal-only semantic proposal approvals; no new HTTP approval endpoints.

## Delivery order

#92 scratchpad; #93 checkpoint; #94 deterministic diff; #95 scoped revision; #96 fork/compare; #97 selective revival; #98 recombination; #99 focus and canvas; #100 conversational protocol; #101 long-cycle UAT. Do not claim later stages before implementation and verification. Use temporary synthetic projects in tests, and distinguish automated simulation from real installed-client UAT.

## Compatibility

The first three implementation slices use additive project-local files under research/evolution, without changing the canonical schema. Supported projects retain their existing IDs; old schema projects need the existing explicit migration before mutations. Checkpoints and drafts are potentially sensitive research content: do not publish them, and include them in appropriate project backups. Missing optional sidecars must not activate any workflow. Corrupt/foreign records fail closed. No automatic merge, release or tag.
