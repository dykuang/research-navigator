# Feature-branch development and acceptance

This process begins with v0.9 (#124) and is intended for subsequent feature versions.

## Workflow

1. Create a feature branch (feat/**) from the current main and a tracking issue with dependent tasks.
2. Open a draft PR early. Keep the canonical scientific state contract intact.
3. Every push and PR update runs feature-validation.yml. The workflow compiles Python, runs all unittest regressions on Linux and Windows, exercises historical user journeys, runs Chromium browser checks and packages an offline synthetic preview.
4. Use the Actions run associated with the exact PR head SHA. Download the preview and screenshot artifacts. The workflow intentionally checks out the PR head SHA for provenance; review and separately test the merge candidate when main changes. Preview success is not proof of regression success.
5. Perform manual UAT against a fresh worktree or a disposable project, record results and fix defects on the feature branch. Never test a real project in CI.
6. Mark ready for review only after all automated checks pass on the latest head and manual acceptance is recorded. Review migration, security, backward compatibility, merge conflicts and main drift. No automatic merge or release. Require the Feature branch test gate in repository rules if administrators want enforcement (the workflow does not configure branch protection).
7. Merge only after approval, and publish releases as a separate decision.

## Get a preview without installation

Open Actions → Feature branch validation and offline preview → the run for the desired commit. Under Artifacts, download research-workspace-preview-<commit>. Extract the entire ZIP, then open canvas/hierarchy.html. All HTML is generated from a new temporary synthetic project. The ZIP includes a manifest with the source commit and SHA-256 for each HTML file, and a README. Artifacts expire after 14 days. Browser screenshots are a separate artifact, including failure screenshots when captured. No source state, logs, environment secrets or chat contents are uploaded. Preview is offline, not an Agent bridge; exported draft belongs to the synthetic fixture and must not be applied to a real project.

## Local repeatable tests

From a main checkout:
```sh
git fetch origin
git worktree add -b test/v0.9 ../research-navigator-v09 origin/feat/v0.9-hierarchical-node-workspace
cd ../research-navigator-v09
python -m compileall -q scripts evals
python -m unittest discover -s evals -p "test_*.py" -v
python -m pip install playwright==1.66.0
python -m playwright install chromium
python evals/browser_check_hierarchy.py --screenshots ci-output/screenshots
python evals/make_workspace_preview.py --output ci-output/preview
```
On Linux runners with missing Chromium OS libraries use playwright install --with-deps chromium. Use a fresh output directory for each preview. All generated project fixtures are removed by TemporaryDirectory, including on normal exceptions. The only retained outputs are the explicit preview and screenshot directories; remove them when finished. The local commands do not install or overwrite a global Skill. To test Agent handoff, use an isolated project-level installation and verify the loaded Skill version.

## Manual acceptance record

Record PR, branch, commit, tester, OS/browser, test date, scenario, expected and observed behavior, screenshot or log, pass/fail, and issue for each failure. Mark each item explicitly; do not treat unchecked items as passing.

- Existing project opens without migration; classic and unified canvas still work.
- Create and enter nested groups; return using breadcrumbs.
- Move nodes, share a canonical dataset via linked references, inspect statuses and boundary relations.
- Drag, pan and zoom; report layout persistence limitations separately.
- Export draft, apply from CLI to disposable fixture, rebuild, reject a repeated stale import.
- Scientific state, evidence and review statuses remain unchanged by hierarchy edits.
- Verify offline operation and rendering, including math where the UI claims rich-text support.
- Review remaining v0.9 acceptance in #118–#122; passing this workflow is not equivalent to finishing unimplemented features.

## CI notes

Push and PR events may both run; superseded runs in the same concurrency group are canceled. Manual workflow_dispatch is only available once the workflow exists on the default branch; until then use push or PR events and Actions reruns. The gate is a check, not a branch rule. Future versions may extend the fixture and browser journey; keep the workflow name and gate stable.

### Runner compatibility
Playwright 1.66.0 was observed installing Chromium successfully on Ubuntu 26.04 in the v0.6 regression workflow. The v0.9 workflow now uses that version and reports its toolchain. Keep browser installation separate from tests. A Windows-only WinError 10053 on an intentionally unauthorized loopback POST may be retried once by that security test; the response must still be HTTP 403 and state unchanged, or the test fails. No general CI retry or skipped security check is permitted.
