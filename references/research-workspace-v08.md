# v0.8 — Research workspace & living brief (development)

## User-facing organization
- Dashboard / Unified Canvas / Classic Canvas share reciprocal navigation. Offline links are relative to the project-local generated bundle; local HTTP links use the actual protected routes. Same-tab capability storage remains origin-local; no HTTP semantic approval added.
- Unified Canvas opens to stage overview, not a fully expanded graph. Stages are presentation groupings, not a mandatory waterfall or scientific dependency. Expand stages selectively, search across stages, use Focus/Lineage or explicitly choose All. Archived nodes have a separate group. Existing saved layouts remain valid; use Reset Layout to adopt stage ordering.
- Arrows follow the recorded direction, with typed color/dashes and labels for small graphs or selected-node relations. Context-only edges remain distinct. No new scientific edge is inferred from the visual layout.

## Living Research Brief
Dashboard tab "当前科研主线" and direct links from both canvases provide a compact document of current confirmed material, with Markdown copy. The uncurated list is derived from the current non-abandoned interview's actually answered questions; pending/deferred/unresolved and invalidated answers are excluded. This is recorded human confirmation, not proof; the project question is labeled as a project record, not an independently approved claim. Distinct interview questions may conflict and must be reviewed by the human; no automatic semantic reconciliation.

The optional project-local `research/brief/current.json` contains at most one confirmed text per stable section: question, background, hypotheses, method, validation, plan, contributions, limitations. It is a curated presentation document, not a replacement for canonical state or interview history. Each section pins exact human-confirmed item or question sources and the research scope/current interview identity. Changed anchors, changed scope or interview restart move the section out of current prose into a review list. A completed historical interview can be explicitly carried forward by approving its cited content again. Superseded text is not displayed in the current document. Canonical events and interview histories remain intact; no automatic scientific confirmation.

Commands:
- `python scripts/research_brief.py ROOT status` (read-only)
- `python scripts/research_brief.py ROOT markdown` (current text, no file write)
- `python scripts/research_brief.py ROOT preview --section question --text TEXT --refs-json JSON`
- Show the proposed prose and actual source records; after explicit confirmation, use `apply` with the same arguments, actual `--approval-digest DIGEST --confirm`. A stale digest requires a fresh preview.
- Reference format: {"kind":"question","interview_id":"actual UUID","question_id":"Q-0001"} or {"kind":"item","id":"actual canonical ID"}. Do not invent IDs, sources, conclusions or user confirmation.
- The document updates dynamically from confirmed interview answers; curated text is changed only by approval. Offline HTML follows the existing canvas lifecycle authorization and needs manual reload. The brief content remains in the dashboard payload; only a digest/count summary is added to the unified graph for freshness detection. Optional brief corruption produces a warning instead of breaking other views.

## Planned next: #106 final research lineage and paper preparation
Select the current document sections and final Claim/Milestone IDs. Build separate scientific evidence, idea evolution, and decision provenance paths from existing recorded relations/events. Treat archived, contradictory, invalidated and missing evidence explicitly. Present a reviewable graph and a paper outline/claim-evidence inventory; require human selection of the final route. Do not infer a complete scientific narrative from stage adjacency, user confirmation, or missing evidence. This is not yet implemented in the first development slice.

### Blueprint Lite — standalone planning HTML (#109)

Use Blueprint Lite when the user wants only a concise research blueprint/plan, not the full graph. Recognize `/blueprint`, `blueprint lite`, “生成科研蓝图”, and “生成轻量计划 HTML” as conversational triggers after Skill activation; these are not registered native slash commands. The portable command is `python scripts/blueprint.py PROJECT_ROOT build --confirm`.

- User explicitly requests a blueprint: generate from current confirmed material. Partial output is allowed with at least one confirmed answer/section, even while Grilling remains active. Do not force interview exit or full scientific entity creation.
- Agent may check `python scripts/blueprint.py PROJECT_ROOT status` at a meaningful consensus checkpoint. `should_suggest` is a conservative heuristic (at least two confirmed answers or confirmed question+method sections; absent/stale output), not scientific readiness. Offer once per meaningful checkpoint within the conversation; respect deferral and do not generate until user accepts. No automatic polling or cross-session suppression is implemented.
- `preview` returns current inputs and a digest; after user approval, use `build --confirm --expected-digest DIGEST` if a preview was shown. A changed preview requires new review. An explicit build request alone may use `build --confirm` without the digest.
- Output: `research/brief/blueprint.html`. No canvas, Bridge, external JS, cloud dependency or scientific mutation; default overview with native closed details and nested disclosure for uncurated questions. Use browser reload/reopen after regeneration. The same command regenerates the fixed output when stale.
- Reuse confirmed Brief sections, including optional `plan` (execution plan/milestones). For concise structured prose, use the existing brief preview/apply with exact confirmed refs and explicit approval. Otherwise display actual confirmed Q&A separately; do not invent methods, timelines, tasks, expected outcomes, conclusions or scientific evidence. Missing sections and unresolved questions are explicitly labeled; a recorded next decision is not execution authorization. Do not copy failed history into the overview.
- If user asks for richer long-term tracking, use the complete workspace and the same canonical records. Do not generate the canvas merely because Lite was built.
- This offline HTML contains private research information even when sections are collapsed; disclosure is a visual behavior, not redaction or access control. Share only with intended recipients. If tools are unavailable, provide instructions or an unsaved draft and state that no HTML was created.
