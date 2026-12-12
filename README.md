# Research Navigator · 科研导航

**从一个模糊的研究想法，到一份可确认、可执行、可追溯的研究计划。**

[English](README.en.md) · [演示导览](docs/demo.md) · [快速安装](#安装) · [使用指南](#快速上手) · [版本记录](CHANGELOG.md)

受 Matt Pocock 的 [grilling-with-docs](https://github.com/mattpocock/skills) 启发，Research Navigator 是面向研究生、科研人员和导师的 **Agent Skill**。它通过多轮科研诘问（Grilling）帮助你明确研究问题、知识缺口、假设、实验设计和执行计划，并将已确认的信息保存在项目中，而不只留在聊天记录里 。

你可以只用它讨论选题、生成一份独立的研究蓝图；也可以随着研究深入，启用科研画布、管理竞争路线和证据，最终整理论文素材。无需在一开始搭建复杂的管理系统。

## 演示：从选题到科研蓝图

**[▶ 观看演示视频（2 分 50 秒，MP4）](https://raw.githubusercontent.com/dykuang/research-navigator/main/research-navigator-demo-web.mp4)** · [视频文件](research-navigator-demo-web.mp4) · [演示内容导览](docs/demo.md)

演示以数学系专项定题为例，比较候选方向、逐步确认约束、先检查文献再收敛知识缺口，最终生成可折叠的 Blueprint Lite。视频为 720p 网页优化版（约 1.23 MB，无音轨）。

```mermaid
flowchart LR
    A["初步研究想法"] --> B["Grilling 多轮确认"]
    B --> C["Blueprint Lite<br/>独立 HTML"]
    B --> D["Living Research Brief<br/>当前科研主线"]
    D --> E["Research Workspace<br/>路线、实验与证据"]
    E --> F["Paper Material<br/>科研路径与论文素材"]
    E -->|"修订与回退"| B
```

## 可以做什么？

| 你的需求 | Research Navigator 如何帮助 |
| --- | --- |
| 想法模糊，不知道如何定题 | **Grilling**：逐轮追问，给出可比较的选项、推荐理由和低成本验证建议；允许自由回答、补充、暂缓和修订。 |
| 只想获得一份研究计划 | **Blueprint Lite**：将已确认的内容生成独立、可折叠的 HTML；不需要建立完整图谱，也无需结束 Grilling。 |
| 长期研究中容易忘记前面的共识 | **Living Research Brief**：维护紧凑的当前科研主线，来源变更时提醒复核；失效内容不混入当前正文。 |
| 研究路线复杂、想可视化关系 | **Research Workspace**：按阶段展开节点、查看假设、实验、证据、决策和里程碑；支持聚焦、筛选、拖动及关系检查。 |
| 实验失败，想回退或尝试其他方向 | **Research Evolution**：草稿、检查点、语义差异、分支比较、选择性回收及重组，保留历史和失败范围。 |
| 准备组会、论文或研究总结 | **Research Lineage**：选择最终贡献和里程碑，分别回查科学证据、思路演化和决策来源，生成待审查的论文材料。 |

HTML 支持常用 Markdown 富文本与 LaTeX 数学公式，渲染资源本地内嵌，现代浏览器可离线查看。

## 安装

### 环境要求

- 已有支持本地 Skill、文件读写及终端命令的 Agent，例如 Codex 或 DeepSeek Harness（DSH）。
- Git 和 Python 3.10+（推荐 3.12）。Research Navigator 的常规运行使用 Python 标准库，不需要额外安装 Node.js 数学渲染依赖；Harness 自身依赖按其安装说明配置。
- 用于查看生成 HTML 的现代浏览器（需支持 MathML）。

**最新正式发布：[v0.9.0](https://github.com/dykuang/research-navigator/releases/tag/v0.9.0)**。v0.9.1 已合并 main，v0.9.2 是稳定性收尾开发版本；以 [Releases](https://github.com/dykuang/research-navigator/releases) 为准。需要可复现安装时检出具体 Release Tag；开发功能请检出对应提交。

### 1. 获取代码

```bash
git clone https://github.com/dykuang/research-navigator.git
cd research-navigator
```

以下安装命令都从这个**源码仓库**运行，不是从科研项目目录运行。

### 2. 选择一个安装位置

<details open>
<summary><b>Codex 与 DeepSeek 共享安装（推荐给多 Harness 用户）</b></summary>

```bash
python scripts/install_harness.py install --provider shared --scope user
python scripts/install_harness.py install --provider shared --scope user --apply
python scripts/install_harness.py doctor --provider shared --scope user
```

默认位置为 `~/.agents/skills/`；自定义 `DSH_AGENTS_HOME` 时以实际配置为准。两个 Harness 都需要启用并识别该共享目录。

</details>

<details>
<summary><b>仅 Codex</b></summary>

```bash
python scripts/install_harness.py install --provider codex --scope user
python scripts/install_harness.py install --provider codex --scope user --apply
python scripts/install_harness.py doctor --provider codex --scope user
```

默认位置为 `~/.codex/skills/`，或 `CODEX_HOME/skills/`。

</details>

<details>
<summary><b>仅 DeepSeek Harness</b></summary>

```bash
python scripts/install_harness.py install --provider deepseek --scope user
python scripts/install_harness.py install --provider deepseek --scope user --apply
python scripts/install_harness.py doctor --provider deepseek --scope user
```

默认位置为 `~/.dsh/skills/`，或 `DSH_HOME/skills/`。参见 [DSH 安装与运行指南](references/harnesses/deepseek.md)。

</details>

<details>
<summary><b>仅安装到指定科研项目</b></summary>

```bash
python scripts/install_harness.py install --provider shared --scope project --project "PROJECT_ROOT"
python scripts/install_harness.py install --provider shared --scope project --project "PROJECT_ROOT" --apply
python scripts/install_harness.py doctor --provider shared --scope project --project "PROJECT_ROOT"
```

将 `PROJECT_ROOT` 替换为实际存在的科研项目根目录（DSH 默认以最近的 Git 根目录作为发现范围）。共享/Codex 安装到 `.agents/skills/`；DeepSeek 专用项目安装改用 `--provider deepseek`，位置为 `.dsh/skills/`。

</details>

无 `--apply` 的安装、升级或卸载命令只预览。安装器会安装两个 Skill：

- `research-navigator` — 主科研工作流。
- `ask-research-navigator` — 使用帮助与工作流推荐。

`doctor` 应报告两个 Skill 的 `exists`、`skill_file_present` 和 `owned_unmodified` 均为 true；随后在实际 Agent 中确认 Skill 可发现并能加载。文件安装成功不等于客户端已经激活。

## v0.9 研究节点工作台
无需 Grilling，可直接打开空白画布，或通过可编辑模板搭建自己的 Blueprint；也可以从已有 Brief 导入当前已确认内容。两种入口共用同一工作区和科研状态边界。

```bash
python scripts/workspace_blueprint.py PROJECT_ROOT open
# 新项目：明确指定 --name "项目名"
```

打开 `research/canvas/hierarchy.html`，通过 Shift+A 新建节点，Shift-click 多选，拖动端口建立关系，双击 Group 进入子画布。节点参数可引用 Markdown，支持全局 Undo/Redo 与布局/视角保存。导出草稿后按指南校验、导入并重建；正式科研记录仍需独立审批。保存后可使用 `workspace_blueprint.py PROJECT_ROOT build-plan` 生成独立 Canvas Blueprint。详见 [v0.9 使用指南](references/hierarchical-workspace-v09.md)。v0.9.0 已正式发布；v0.9.1 开发版增加从左到右的依赖布局、独立目录展开、状态编辑和断连/删除两种操作。画布只修改逻辑组织与工作区元数据，绝不会因为节点删除、移动或修改而删除、移动或覆写实际实验文件、脚本、数据集或 Markdown。

## 快速上手

**1. 打开科研项目。** 在 Agent 中打开实际研究文件夹，不是 Research Navigator 源码仓库。新项目由 Agent 在你授权后初始化；已有项目直接恢复，不要再次初始化。

**2. 显式调用 Skill。** 不需要先生成 HTML，也不需要记忆一组复杂命令。可以直接说：

> 使用 research-navigator，帮我开展持续的科研 Grilling。我目前只有一个大致的方向，请逐步明确研究问题、文献缺口、可行方案和验证计划，直到我确认结束。

Agent 会根据实际项目状态提问、记录确认后的答案，并在合适时推荐生成蓝图或工作台。支持原生问答工具的客户端可展示选择器，否则使用普通聊天选项与自由输入。

**3. 按需生成结果。** 

> 使用 research-navigator，根据目前已确认的共识生成 Blueprint Lite。

输出为 `research/brief/blueprint.html`，可以直接用浏览器打开。默认展示框架，点击章节标题展开正文与公式；未确认的信息不会被冒充为已达成的共识。

**4. 下次继续研究。** 重新打开同一个科研项目并显式加载 Skill：

> 使用 research-navigator，读取此项目已有的研究状态与 Grilling 记录，从未完成的问题继续，不要重新初始化。

### 两种使用方式

| | Blueprint Lite | 完整科研工作台 |
| --- | --- | --- |
| 适用情况 | 选题、开题、短期研究方案 | 长期、多路线、多实验科研 |
| 使用入口 | 自然对话 / Grilling | 直接画布 / 模板 / 自然对话 / Grilling（可选） |
| 主要输出 | 独立 HTML 蓝图 | 当前主线、阶段化节点图、实验/证据及论文素材 |
| 是否需要启动本机服务 | 否 | 只读浏览不需要；语义提案可选 |
| 能否继续升级 | 使用相同项目和确认记录进入完整模式 | 可以继续维护蓝图 |

### 更多自然语言示例

| 想做的事情 | 可以这样对 Agent 说 |
| --- | --- |
| 开始选题 | 帮我比较这几个方向，优先考虑可验证性、算力和已有研究。 |
| 文献与基线 | 先澄清现有方法和真正的知识缺口，不要凭空声称创新。 |
| 实验设计 | 帮我明确 Baseline、评价指标、对照实验及停止条件。 |
| 更新科研主线 | 根据最新确认的范围修订当前科研主线，并标出待复核内容。 |
| 切换路线 | 比较两条路线的实际证据，保留失败记录，先预览修订影响。 |
| 生成画布 | 基于当前研究状态生成统一科研画布。 |
| 整理论文素材 | 和我确认最终 Claim 与里程碑，再提取对应证据和研究路径。 |
| 查看帮助 | 使用 ask-research-navigator，介绍适合我当前阶段的工作流。 |

## 常用输出与命令

以下命令从源码或已安装的主 Skill 目录执行，`PROJECT_ROOT` 指实际科研项目目录。

| 操作 | 命令 | 输出 |
| --- | --- | --- |
| 生成/更新蓝图 | `python scripts/blueprint.py PROJECT_ROOT build --confirm` | `research/brief/blueprint.html` |
| 查看当前科研主线 | `python scripts/research_brief.py PROJECT_ROOT markdown` | Markdown |
| 生成/更新完整工作台 | `python scripts/canvas_lifecycle.py PROJECT_ROOT generate --confirm` | `research/canvas/unified.html`、`research/dashboard/index.html` |
| 查看访谈状态 | `python scripts/interview.py PROJECT_ROOT status` | 当前访谈 |
| 工作区健康检查（v0.9.2） | `python scripts/workspace_hierarchy.py PROJECT_ROOT doctor` | 只读检查及修复预览 |
| 工作区检查点 | `python scripts/workspace_hierarchy.py PROJECT_ROOT checkpoints` | 历史快照 |
| 校验已有项目 | `python scripts/validate_state.py PROJECT_ROOT` | 状态校验报告 |

已存在的 HTML 是快照；研究内容更新后按需重新生成并重新打开浏览器。Canvas 的同步更新策略也可以在明确授权后启用。

<details>
<summary>进阶：最终科研路径与本机交互提案</summary>

预览选定的实际 Claim/Milestone 与当前主线章节：

```bash
python scripts/research_lineage.py PROJECT_ROOT preview --target CLAIM_ID --section contributions
```

确认具体材料后使用相同选择与真实预览 digest：

```bash
python scripts/research_lineage.py PROJECT_ROOT export --target CLAIM_ID --section contributions --approval-digest DIGEST --confirm
```

输出 `research/brief/paper-material.html`。这是科研材料审查包，不是自动生成的科学结论或完整论文。

需要在画布提出语义修改时，可运行 `python scripts/local_editor.py serve PROJECT_ROOT` 启动受保护的本机服务。浏览器只提交提案，真实修改仍需交互终端批准。参见 [本机安全说明](references/local-bridge-security.md)。

</details>

## 更新与跨 Harness 使用

在原源码仓库获取目标版本；稳定版本请检出对应 Tag，开发版本才使用 `git switch main` / `git pull --ff-only`。从 v0.9.2 候选源码可使用安全升级：
```bash
python scripts/install_harness.py doctor --provider shared --scope user
python scripts/install_harness.py upgrade --provider shared --scope user
python scripts/install_harness.py upgrade --provider shared --scope user --apply
python scripts/install_harness.py doctor --provider shared --scope user
```
先停止相关会话，并使用原安装的 provider/scope。升级拒绝修改过、缺失或无安装清单的 Skill；自动备份旧的两个 Skill 到安装根目录的相邻私有目录，失败时尝试回滚。保留备份并核对报告；若中断或回滚失败，停止并检查报告路径，不要强制清理。旧安装器无 upgrade 命令，需从新版源码执行。手工安装或编辑过的目录先独立备份、人工处理。升级不修改科研项目中的 research/。旧客户端不能保证读取新增工作区字段，回退 Skill 前请保留项目副本并检查兼容性。

在 Codex 和 DeepSeek 之间继续同一项目时，使用相同科研根目录，显式加载 Skill，读取既有状态/访谈记录。安装位置、Skill 发现、原生选择器能力取决于实际客户端配置；本工具不会自动同步对话历史。详见 [Harness 兼容协议](references/harnesses/contract.md)。

## 科研记录、隐私与边界

Research Navigator 保存和组织科研决策，而不代替科学验证。用户确认的假设不等于已经证实的结论；原始文献、实验配置和结果仍需独立检查。旧失败路线不被静默删除，画布布局不改变科学证据，HTML 不会直接批准科研状态写入。

研究信息保存在指定项目的 `research/state/`、`research/interviews/` 等目录中，蓝图和画布是派生展示。建议版本控制与备份。HTML 即使折叠也包含原始信息；离线渲染不意味着 Agent 的模型请求也完全本地。分享或发送未发表科研资料前，请检查模型服务及客户端的数据策略。

## 文档与开发

| 主题 | 入口 |
| --- | --- |
| Agent 工作流 | [SKILL.md](SKILL.md) |
| Grilling 访谈 | [持续访谈](references/interview-v041.md) · [选项与 Other](references/interview-v042.md) |
| 画布 | [使用指南](references/canvas-guide.md) · [统一画布](references/unified-canvas-v06.md) |
| 科研演化 | [回退、分支及重组](references/research-evolution-v07.md) |
| 蓝图、科研主线、论文材料 | [工作台与文档协议](references/research-workspace-v08.md) |
| 数学公式 | [离线富文本渲染](references/rich-text-math.md) |
| CLI / 数据与安全 | [命令示例](references/cli-recipes.md) · [状态模型](references/state-schema.md) · [证据规则](references/evidence-policy.md) |
| 版本及开发历史 | [CHANGELOG](CHANGELOG.md) · [历史开发记录](docs/development-history.md) · [Releases](https://github.com/dykuang/research-navigator/releases) |

开发者可运行 `python -m unittest discover -s evals -p 'test_*.py' -v`。GitHub Actions 包含 Linux、Windows 和 Chromium 自动化回归；实际 Codex/DeepSeek 客户端与真实研究项目验收仍是独立工作，不应将合成测试当作科研验证。

欢迎通过 [GitHub Issues](https://github.com/dykuang/research-navigator/issues) 反馈使用场景、安装问题或功能建议。

MIT License · [LICENSE](LICENSE)
