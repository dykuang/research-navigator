# v0.6.1 — Conversational Canvas Lifecycle

Conversation is primary. Research state is authoritative. Canvas is a progressively enriched, permission-aware projection.

## Authority and decisions

The lifecycle registry `research/canvas/lifecycle.json` is presentation metadata only, versioned and bound to the existing project ID. Missing metadata does not imply consent. Invalid, foreign or unsupported metadata fails closed; do not overwrite it automatically. The scientific state, interview, context links and layout remain in their existing stores. No lifecycle command approves a scientific claim, experiment, milestone, archive/revival or semantic proposal.

The lifecycle records suggestion preference (ask or never), last offered structural fingerprint, decision (not-proposed, proposed, deferred, declined, accepted), separate update policy (manual or on-change), and last verified snapshot. Freshness is derived, not a stored promise: not-generated, untracked legacy snapshot, legacy-classic-only, fresh, stale, or regeneration-failed. A missing/changed output cannot be fresh. Existing v0.6.0 HTML is usable without migrating science or asking for a first build again; its provenance remains unknown until rebuilt.

## Conversation checkpoint

After explicit Skill activation, and after confirmed scientific/interview state changes, inspect status and preview without writing. An active research question plus connected scientific entities, competing hypotheses/routes, or a confirmed interview answer can justify an offer. Ignore placeholder answers and SessionRef-only edges. Explain why now and allow generate, defer, never suggest, or preview. A preview must not create HTML or record consent. Persist an offer only when actually presented; repeat neither a pending unanswered offer nor a deferred offer until meaningful structure changes. An explicit re-enable after never clears the previous offer fingerprint. Never suppress explicit manual generation.

Generate only on actual user request; permission to generate is not permission to rebuild on future changes. Manual is the conservative default. A separate explicit choice enables synchronous on-change rebuilds. No background process. Explicit CLI confirmations are audit assertions, not identity authentication. A new independent session must reload the Skill and recover the same root; completed Grilling stays completed.

## Revision and provenance

Use canonical graph and effective layout digests with project, interview and context revisions. Compare current inputs against the actual snapshot; use existing builder chain and verify output. A concurrent mutation or build failure must not turn into a false success, erase research state or overwrite damaged metadata. Retry is explicit; no automatic retry loop.

An offline file describes its build-time data only. Report path, revision, counts and whether the user needs to reload; never assert that a browser is open or has refreshed. The local bridge remains protected by token/Origin and terminal-only semantic approval. Live notices, if implemented, are read-only. No remote service, transcript scanning, or implicit Harness activation.

## Acceptance

- New conversation needs no HTML; deterministic opportunity and persisted decision.
- Legacy snapshots remain readable; explicit manual generation always available.
- Independent process recovery, no-op idempotence, stale detection, failed build isolation.
- Linux 3.10/3.12, native Windows 3.12, Chromium and real-client manual UAT tracked separately.
- No merge, tag or release without explicit owner instruction.

## CLI integration and migration

An existing classic-only snapshot is recognized by the embedded project identity, graph/layout schema and intact HTML envelope; foreign or truncated files are not proof of a usable Canvas. Legacy exports are not adopted as update authorization. Use an explicitly authorized generate/refresh to record verified provenance; no scientific state migration is needed for an already supported project.

After successful mutation, update_project, interview, v02_project, v03_project, canvas_views and the interactive local_editor approve CLI check the lifecycle (legacy CLIs only when a registry exists). Old JSON stdout shapes are preserved for the latter five; a separate Canvas lifecycle record on stderr reports an actual rebuild, stale output or failure. Read-only commands, previews and proposal queueing do not trigger builds. Library callers must invoke checkpoint after committing; no HTTP handler is granted new permissions. A build failure cannot undo the committed mutation. Reload the browser manually.
