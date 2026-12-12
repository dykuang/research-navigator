# Research Navigator

**Turn an exploratory research idea into a reviewable, actionable and traceable research plan.**

[简体中文](README.md) · [Demo walkthrough](docs/demo.md) · [Changelog](CHANGELOG.md)

Research Navigator is an Agent Skill for graduate students, researchers and advisors. Through structured, persistent research interviews (**Grilling**), it helps clarify research questions, gaps, hypotheses, experiments and next steps. Confirmed information lives in the research project, not just the chat history.

Start with a conversation and an independent, collapsible HTML blueprint. Add a full workspace only when the project needs more structure.

## What can I do?

| Capability | Purpose |
| --- | --- |
| Grilling | Ask focused questions, compare options, collect free-form answers and notes, resume across sessions. |
| Blueprint Lite | Generate an offline HTML research plan without a canvas or ending the interview. |
| Living Research Brief | Maintain a concise, current, source-anchored research document; flag stale information for review. |
| Research Workspace | Explore stage groups, nodes, routes, experiments, evidence and milestones with progressive disclosure. |
| Research Evolution | Capture checkpoints, compare changes, fork or recombine routes and revisit ideas without erasing history. |
| Research Lineage | Review selected claims, actual evidence, idea evolution and decision provenance; export paper material for review. |

The HTML views include offline MathML rendering of common LaTeX formulas and a safe subset of Markdown. Modern browser support is required.

## Demo: from an initial topic to a research blueprint

**[▶ Watch the demo (2:50, MP4)](https://raw.githubusercontent.com/dykuang/research-navigator/main/research-navigator-demo-web.mp4)** · [Video file](research-navigator-demo-web.mp4) · [Walkthrough](docs/demo.md)

Follow a mathematics research topic from candidate directions and constraints through literature-gap checks and Grilling to a collapsible Blueprint Lite. The video is a silent, web-optimized 720p MP4 (approximately 1.23 MB).

## Install

Requires Git, Python 3.10+ (3.12 recommended), an Agent Harness with filesystem and terminal access, and a modern browser. The latest published stable release is [v0.9.0](https://github.com/dykuang/research-navigator/releases/tag/v0.9.0). v0.9.1 is merged into main; v0.9.2 is a stability candidate. Pin a release tag for reproducibility; see [Releases](https://github.com/dykuang/research-navigator/releases).

```bash
git clone https://github.com/dykuang/research-navigator.git
cd research-navigator
```

Choose one provider and run from the source checkout. For a shared user-level installation:

```bash
python scripts/install_harness.py install --provider shared --scope user
python scripts/install_harness.py install --provider shared --scope user --apply
python scripts/install_harness.py doctor --provider shared --scope user
```

| Provider | Default user skills directory |
| --- | --- |
| shared | `~/.agents/skills/` |
| codex | `~/.codex/skills/` |
| deepseek | `~/.dsh/skills/` |

Replace `shared` consistently with `codex` or `deepseek` for a dedicated install. For project scope, use `--scope project --project "PROJECT_ROOT"` instead. Shared/Codex project installs use `.agents/skills/`; DeepSeek uses `.dsh/skills/`. Custom home settings and client discovery configuration may override defaults. The installer installs both `research-navigator` and the help Skill `ask-research-navigator`. Commands without `--apply` preview the operation; doctor verifies files, not actual client activation.

See the [DSH guide](references/harnesses/deepseek.md) and [Harness contract](references/harnesses/contract.md) for activation and fallback details.

## v0.9 hierarchical workspace
Grilling is optional. Open a blank canvas, insert an editable starter template, import a current confirmed Brief, or resume an existing workspace. Both entry paths preserve the same canonical research authority.

```bash
python scripts/workspace_blueprint.py PROJECT_ROOT open
# For a new project, explicitly provide --name "Project name".
```

Open `research/canvas/hierarchy.html`. Use Shift+A to add nodes, Shift-click to select multiple cards, drag sockets to connect, and double-click a group to enter its scope. Node parameters reference project Markdown files; Undo/Redo and scope cameras are supported. Export and apply the reviewed workspace candidate before rebuilding; scientific writes still require approval. Generate an independent Canvas Blueprint with `workspace_blueprint.py PROJECT_ROOT build-plan`. See [v0.9 guide](references/hierarchical-workspace-v09.md). v0.9.0 is released; v0.9.1 development adds prerequisite-first layout, independent Explorer disclosure, planning status, and disconnect-versus-delete controls. Canvas edits affect workspace metadata only; they never delete, move, rename or overwrite actual experiment files, scripts, datasets or Markdown.

## Quick start

Open the actual research project in the Agent, not the Skill source directory. Explicitly load `research-navigator`, then ask:

> Help me start a persistent Grilling interview for this research project. Clarify the research question, knowledge gap, candidate methods and validation plan step by step. Ask before ending the interview.

When enough information is confirmed:

> Generate a Blueprint Lite HTML from the current confirmed research information.

Open `research/brief/blueprint.html`. A collapsed overview is shown first; expand the sections you want to inspect. You can keep interviewing, update the plan and later enable the full workspace.

In a new session:

> Load research-navigator and resume the existing project and interview. Do not initialize it again.

Native question UI depends on actual Harness tools; ordinary chat with custom answers remains available. The `/blueprint` phrase is a conversational alias, not a registered native slash command.

## Common commands

Run from the source or installed main Skill directory; replace `PROJECT_ROOT` with your actual research folder.

| Action | Command |
| --- | --- |
| Generate/update Blueprint Lite | `python scripts/blueprint.py PROJECT_ROOT build --confirm` |
| Read current Brief | `python scripts/research_brief.py PROJECT_ROOT markdown` |
| Generate/update workspace | `python scripts/canvas_lifecycle.py PROJECT_ROOT generate --confirm` |
| Check interview | `python scripts/interview.py PROJECT_ROOT status` |
| Validate existing state | `python scripts/validate_state.py PROJECT_ROOT` |

The workspace contains `research/canvas/unified.html` and `research/dashboard/index.html`. Generated HTML is a snapshot; regenerate and reopen after updates. Review a final route with `python scripts/research_lineage.py PROJECT_ROOT preview --target CLAIM_ID --section contributions`; export only after approving the exact preview. See the [workspace guide](references/research-workspace-v08.md).

## Update and resume

Check out the target release tag (or the desired development commit) in the full source repository. Stop the running skill processes. From v0.9.2 candidate source, use the original provider and scope:
```bash
python scripts/install_harness.py doctor --provider shared --scope user
python scripts/install_harness.py upgrade --provider shared --scope user
python scripts/install_harness.py upgrade --provider shared --scope user --apply
python scripts/install_harness.py doctor --provider shared --scope user
```
The upgrade refuses modified, missing or unowned bundles, stages and verifies new files, retains both old bundles in a private sibling backup directory and attempts rollback on failure. Preserve backups; inspect reported paths after interruption. For old/manual installations, use the new full checkout and resolve ownership conflicts manually without overwriting edits. Project research files are untouched. Old clients may not read new workspace fields, so check compatibility before rolling back. Rebuild HTML with the updated skill. Workspace doctor/checkpoints/restore/repair are described in the [workspace guide](references/hierarchical-workspace-v09.md).

Use the same research root when switching between Codex and DSH. Explicitly reload the skill and recover the saved state; the tools do not automatically transfer chat transcripts.

## Research integrity and privacy

Human-confirmed plans are not scientific validation. The system organizes recorded decisions and evidence; it does not independently prove scientific claims, search every paper, execute experiments automatically or infer missing provenance. Offline HTML is read-only scientific presentation; the optional localhost proposal bridge requires separate terminal approval. Collapsed content is still present in the HTML. Offline rendering does not guarantee that the Agent/model API is offline; review the client's data handling before sharing unpublished research.

## Learn more

- [Agent Skill protocol](SKILL.md), [Grilling guide](references/interview-v041.md), [question choices](references/interview-v042.md)
- [Canvas guide](references/canvas-guide.md), [research evolution](references/research-evolution-v07.md)
- [Workspace, Blueprint and paper material](references/research-workspace-v08.md), [math rendering](references/rich-text-math.md)
- [CLI recipes](references/cli-recipes.md), [evidence policy](references/evidence-policy.md), [local bridge security](references/local-bridge-security.md)
- [Changelog](CHANGELOG.md), [historical development notes](docs/development-history.md), [Releases](https://github.com/dykuang/research-navigator/releases)

Automated Linux/Windows and Chromium regression tests are available; native installed-client and real-project visual acceptance remains separate. Report problems and suggestions through [GitHub Issues](https://github.com/dykuang/research-navigator/issues).

MIT License · [LICENSE](LICENSE)
