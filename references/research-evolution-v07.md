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

## Implemented evolution commands (#95–98, pending CI)

Use `research_evolution.py ROOT preview --request-json JSON`, then show the
actual returned request, anchors, affected records, shared references and
branch constraints to the user. Only after explicit approval of that exact
preview, run `research_evolution.py ROOT apply --request-json JSON
--approval-digest DIGEST --confirm`. The digest binds canonical state,
request and recorded parent versions; it is an optimistic concurrency guard,
not authentication. The same preview is invalid after any canonical write.

Modes:
- revise: create a new unverified ResearchQuestion/Hypothesis/Idea/Method/
  ExperimentPath. Mark affected current scientific records for review without
  overwriting old descriptions or raw observations.
- fallback: derive a new candidate from an explicit checkpoint and preserve
  later work. The parent must still be active; archived work uses revival review.
- fork: create a new ResearchBranch from one pinned branch. Explicit goal,
  stop conditions and eligible unchanged shared resource IDs are required.
- cherry-pick: first complete the existing user-approved component revival
  review; then use a separate approved evolution preview with matching new
  conditions. Preserve the original archive tombstone; do not reactivate it.
- recombine: create a new ResearchBranch with two or more active parents.
  Compare recorded goals and stop conditions; select shared references
  explicitly. No inherited scientific result, approval or execution permission.

Example request (IDs are illustrative, never invent real IDs):

```json
{
  "mode": "fork",
  "parents": ["BR-0001"],
  "title": "Alternative candidate",
  "description": "New assumption to test",
  "reason": "Compare under independent conditions",
  "goal": "Test generalization",
  "stop_conditions": ["Stop if no improvement"],
  "shared_ids": []
}
```

`compare --route BR-0001 --route BR-0002` returns recorded branch goals,
stop conditions and shared/exclusive members. It does not rank scientific
merit or automatically infer evidence transfer. Multi-parent provenance is
recorded as derived-from edges and version anchors in canonical events.

Core question replacement is explicit: use revise with
`replace_project_question: true` and a current ResearchQuestion entity whose
title matches the project question. The engine conservatively flags current
planning/claim records for review even when a dependency was not recorded.
Raw results, existing experiment runs and shared resources are not rewritten.
Existing legacy `set-project` remains available and now shares the conservative
scope review rules when the core question changes. It records before/after
values and preserves prior observations, shared resources and stronger block
states, but does not create a versioned candidate or require a preview digest;
use the evolution workflow for full scoped scientific revision. The CLI supports optional target_route for cherry-pick; the selected route must be active/current/non-rejected and is included in the approval preview. The original archive stays intact.

## Workspace and user journey (#99–101)

`research_workspace.py ROOT status` returns persisted focus revision, active focus, draft count, checkpoint summaries and canonical lineage events. Use `focus --route ID --expected-revision N --confirm` or `focus --clear --expected-revision N --confirm` to change presentation-only focus. Stale selections fail; archived focus is not silently replaced. Canvas Focus/Lineage and compare selectors do not persist changes or authorize science. The graph includes checkpoint labels and IDs, lineage references and draft counts, never unpromoted draft text or full checkpoint snapshots. The full historical snapshot remains accessible only by explicit checkpoint show --full. Existing authorized canvas update policy covers CLI changes to these metadata; manual mode requires regeneration and reload.

The unified Canvas shows the latest 20 checkpoints and lineage events, direct branch members, shared member counts and recorded next actions. The CLI returns the full recorded history. Comparison is structural, not a scientific ranking or conflict detector. Missing/corrupt optional presentation metadata produces a warning without blocking canonical work. The Agent protocol is in SKILL.md. The 42-step synthetic journey tests long-cycle state semantics, not actual human usage or an installed Harness. Real-client UAT remains separate.
