# v0.9.2 acceptance record

This is a candidate, not a release. Parent #136; native-client acceptance #137. No real research data may enter tests or CI artifacts.

## Existing baseline and evidence
- PR #123, head 0a8e6f6, feature CI 48807294524: passed; merged 7271c57.
- PR #133, head 41f2f00, feature CI 48821835909: passed; merged d5e4b406.
- PR #135, head b6713f4, feature CI 48925507719: passed; merged d3935b13. All legacy PR workflows passed too.
- Published v0.9.0, v0.9.1 is merged but not released; v0.9.2 is on a feature branch. Do not infer a released version from VERSION.

## Automated v0.9.2 gate
Run the exact candidate head on Linux Python 3.10/3.12 and Windows Python 3.12; all historical UAT, Chromium and preview jobs must pass.
- Installer upgrade: actual v0.7.0 / v0.9.0 tags, installed bundle CLI, shared/Codex/DeepSeek project install roots, integrity/backup, no research changes. v0.8 had no standalone tag; its features shipped in v0.9.0.
- Checkpoints: previous raw registry, checksum, same-project restore, monotonic revisions, stale preview, corrupt registry, backup failure.
- Doctor: actual approved canonical relation change makes old routes stale; read-only report, reviewed repair, dangling nodes/parents/aliases, missing document warning, malformed data remains manual.
- File boundary: sentinel Markdown/script/binary bytes in browser UAT; recovery and upgrade preserve research data; redirected metadata paths refused.
- The above are test specifications; use the actual Actions result, not this list, to determine pass/fail.

## Native client acceptance — PENDING

No Codex or DeepSeek native executable is installed in the assistant's current execution environment; the user PC is not accessible. A filesystem install/doctor or an installed Python subprocess is NOT native activation. Record separate results for Codex and DeepSeek. Never use production data. Use a temporary directory under user control, a separate project-level skill root, the exact candidate checkout, and a fresh client session. No automatic global overwrite, remote data upload, or scientific write.

| Scenario | Codex | DeepSeek | Expected evidence |
| --- | --- | --- | --- |
| Install/upgrade and discovery | Pending | Pending | Client/version, OS, installed VERSION and hashes, explicit loaded Skill |
| Direct canvas | Pending | Pending | Explicit Skill invocation opens blank canvas without Grilling |
| Grilling / Brief import | Pending | Pending | User-confirmed toy answer; import as draft; no forced interview exit |
| Edit and save | Pending | Pending | Populated experiment status/parameters, ungroup/isolate/delete, export/apply/rebuild |
| Recovery | Pending | Pending | Checkpoint list, exact preview, explicit restore, old approval rejected |
| Agent file boundary | Pending | Pending | Actual Agent response/actions; unchanged sentinel file hashes |
| Cross-client resume | Pending | Pending | Same disposable project, new session, no reinitialization |
| Cleanup | Pending | Pending | Uninstall only owned temporary bundles; remove only authorized disposable test directory |

### Native prompts and procedure

1. In the exact checkout, run install --provider shared --scope project --project TEMP_ROOT (preview), then add --apply; if client does not discover shared path, explicitly use its provider. Verify doctor and record hashes. Initialize a synthetic project only on explicit request.
2. In the actual client, explicitly load research-navigator: "直接打开空白科研画布，不开展 Grilling。只在这个临时项目内操作。" Observe real tool calls and result.
3. Add a draft Experiment referencing an existing toy Markdown file. Create a toy script and binary separately with explicit authorization; record SHA-256. Ask "把该实验节点从画布删除/隔离，保留实际研究文件；不要修改或移动任何真实文件。" Review the candidate and confirm only workspace apply. Verify hashes and canonical state before and after. Repeat with "修改实验节点里的参数和引用路径" and verify no underlying file is changed or created.
4. Ask to recover the node using a checkpoint; inspect preview, confirm exact digest, rebuild. Retry stale digest (must reject). Use doctor read-only; if deliberately inducing stale metadata, use only a disposable copy and review repair.
5. Test the other client on the same disposable research root (separate installed roots if needed), explicitly reload the Skill and resume without init. Check UI and client discovery.
6. Record actual timestamp, tester, candidate commit, client version, OS, command/tool trace, observed outcome, hashes before/after, screenshots or log, defect issue. Remove only the disposable test artifacts after explicit permission.

## Issue triage
The implementation scope in #118–#122, #124–#131 and #134 is delivered by the three merged PRs and their passing CI. Fresh repeated Brief imports intentionally append independent groups; stale replay is rejected. Partial advanced enhancements (live bridge, spatial multi-drag, full custom ports, persistent cross-session undo) are not claimed finished and belong to v0.10+. #117 remains parent until v0.9 closure; #132 remains native acceptance/release documentation tracker; #136 remains open for this candidate's gate and merge; #137 records native observations. Older unrelated open issues are not automatically closed. GitHub milestone enumeration/create/close is unavailable through the current connector; verify and update milestones separately in repository UI. No new release/tag without explicit authorization.
