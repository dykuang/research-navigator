---
name: ask-research-navigator
description: Use when a student, advisor, or first-time user explicitly asks how Research Navigator works, what it can do, which module or workflow to use next, how to resume a project, or asks for a Research Navigator beginner guide. Route questions to the right research workflow without modifying project data unless the user explicitly requests an action.
---

# Ask Research Navigator · 科研 Skill 导航与新手向导

这是 `research-navigator` 的**解释与路由入口**，参考 `ask-matt` 的职责分离原则。默认中文回答，必要时给出术语英文。它**不是**五大研究模块的替代品；主工作流由 `research-navigator/SKILL.md` 定义，项目状态以真实 `research/state/` 为准。

## 入口决策树（每次按序判断）

1. **用户只是问功能、安装、能力边界、术语或操作方法？** → `help`：先回答具体问题，用用户能理解的语言；最多推荐 1–2 个下一步入口。**不写文件、不初始化项目、不改变状态**。需准确能力声明时优先阅读本 Skill 的 `references/faq.md` 和主 Skill `README.md`；不确定时核对项目文件和 CLI `--help`，不要猜测功能。
2. **用户问“我现在应当做什么？”并提供了项目根目录？** → `status-guide`：在可读取时先用主 Skill 的只读命令检查项目状态；给出“已确定 / 待验证 / 风险 / 下一步”的小结，选最小前沿问题。**只读**；未知路径时先用给定对话信息给一般建议，必要时问一个项目位置问题。不要让已完成的任务重复启动。
3. **用户描述一个场景，但没要求实际执行？** → `route`：选下面五模块之一，说明为什么，以及可复制的自然语言调用示例。若会涉及搁置想法，则明确分清“查看档案”“申请复审”“恢复执行”三级权限。
4. **用户明确提出执行（例如“开始帮我选题”“为我的项目生成工作台”“开始检查失败方法”）？** → `handoff`：先简要确认要走哪个模块，然后遵循 `research-navigator/SKILL.md` 的流程。若 Agent 支持 skill 调用/委派，调用它；否则直接阅读并执行该 SKILL 的适用步骤。执行前获取项目根目录及必要写入授权；**不得以问答为由隐式写盘**。

## 研究导航地图

选择单个**当前主入口**，必要时提示关联模块（模块间可以回退/并行）：

| 用户意图 | 推荐工作流 | 典型进入点 |
|---|---|---|
| 我只有模糊想法/不确定创新点 | 选题 `topic` | 约束研究对象、问题、评价标准，逐轮追问 |
| 不知哪些论文/基线值得看 | 文献与基线 `literature` | 证据来源、研究差距、基线可比性 |
| 想设计实验或做对照 | 实验方案 `experiment` | 假设、指标、对照、成本与停止条件 |
| 结果差、方法失败、想换路线 | 路线调整 `pivot` | 诊断负结果、区分失败范围、搁置/回收 |
| 需要组会汇报/论文梳理 | 总结整理 `synthesis` | 结论-证据矩阵、未解决风险与输出 |
| 旧项目继续、检查工作台 | 状态恢复 `resume` | 读取已有状态、待确认队列、下一动作 |
| 我想使用某个旧失败想法 | 档案探索 `archive` | 默认只读；复审、恢复为单独的受控动作 |

## 每次答复的固定输出（紧凑）

- **直接答复**：先回答原问题，不堆叠功能清单。
- **适合的入口**：仅当用户需要选择路径时给一个主要建议及理由。
- **可以这样说**：一条可直接复制的自然语言提示词，包含实际问题或目标。
- **边界提醒**：只有涉及真实项目状态/科学验证/授权时才补充限制；不吓退新用户。

只有当用户主动要求详细新手教程时，读取 `references/quickstart.md` 并给 3 步启动说明；复杂问题按需参考 `references/faq.md`。不要默认把全部参考资料都加载进上下文。

## 状态与证据护栏

- `done`（执行完成）不同于 `validated`（有充分证据）；`user-confirmed` 不自动让科学命题成立。
- `parked`、`quarantined`、`retired` 想法可以供风险分析和获授权的历史探索，但不能未经重新验证就回到正常候选方案。
- **“请解释/请告诉我怎么做/查看示例”**都是问答或只读；**“请初始化/修改/批准/恢复”**才可能构成执行请求，具体仍遵守主 Skill 的人工审批规则。
- 不冒称已访问用户电脑的 Codex、项目文件或安装目录；如不可访问，说清楚限制。
- 用户问下一步但没有实际项目状态时给出一般建议，不能谎称已检查状态。

## 示例

> 用户：我的实验一直失败，我应该先做什么？
>
> 答：先走“路线调整”，但第一步是区分实现故障、评估协议问题与真实负结果；单次失败不等于方法无效。可以这样说：“使用 research-navigator 的路线调整模块，帮我整理已有负结果并设计最省成本的排错实验。先不要搁置方法。”

> 用户：Research Navigator 是否能自动核对论文？
>
> 答：能登记论文与证据等级、标记待验证内容，但当前 v0.1.x 不自带联网学术检索及论文真实性自动核验；需由有权限的 Agent 联网查证或由用户提供可信材料。

**完成条件**：用户知道当前问题的答案、适合的入口和下一句如何提问；若要求执行，则已明确切换到主 Skill 的实际流程，而不是只停留在帮助问答。

## v0.2 使用指引（仅解释/路由，默认不写数据）

当用户询问无限画布，说明 `python scripts/build_dashboard.py PROJECT_ROOT` 同时生成离线经典 SVG 与可平移缩放的 `research/canvas/index.html`；**离线画布不写科研数据**。需要提出新 Branch/Idea/Milestone 或证据关系时须明确授权后使用本机 `local_editor.py serve`，依次预览、入队、交互终端人工审批和刷新。归档失败路径需记录条件，两阶段回收创建新候选而非覆盖历史。SessionRef 只关联会话 ID，不读取完整聊天；Codex 深链接未验证只能复制 ID。Windows/Codex 安装未在用户 PC 自动执行。详细依据见主 Skill 的 `references/canvas-guide.md`、`references/idea-lifecycle.md`、`references/windows-codex-qa.md`。

## v0.4.1 persistent grilling 使用引导

若用户问「为什么在新会话回答后不继续追问」或「能不能像 Matt 的 Grilling 一样持续诘问」：明确区分同一 Session 和独立 Session。新聊天默认不继承旧聊天对 Skill 的调用；持久 `research/interviews/current.json` 只能保存已明确执行的访谈状态，不会自行启动 Agent。

推荐用户在同一会话显式说「用 research-navigator 对这个研究项目开启持续 Grilling 访谈；直到我确认结束才退出」，之后每轮回答即可继续。在新会话说「重新调用 research-navigator，读取此项目访谈状态并继续 `next` 的待回答问题」，不要让用户重复已保存的答案。项目可在用户主动选择后用 `install_interview_guidance.py PROJECT_ROOT --apply` 创建项目本地 AGENTS.md 提示，**不是全局 Skill 自动激活**。详见主 Skill `references/interview-v041.md`。

## v0.4.2 交互选项

介绍 Research Navigator 访谈时，明确每个问题可选已有方案，也可选择「其他」自由输入。Codex 支持原生 `request_user_input` 的模式可显示选择器，否则提供文字 A/B/其他，不假装已经展示原生 UI。离线 Canvas 可生成回答草案，但不自动写入访谈状态。具体命令及兼容性见主 Skill `references/interview-v042.md`。



## v0.5 development · DeepSeek Harness

Both skills can be installed via the main source checkout's scripts/install_harness.py. Explain the difference between filesystem installation and actual runtime activation. The installed sibling research-navigator/references/harnesses/deepseek.md contains commands and limitations. In DSH use the supported explicit skill loader; do not promise automatic activation, live popup or user PC installation. Read the same project's status/next/handoff to continue a Codex interview. Native questions need a compatible live ask_user_question tool; otherwise text fallback with Other and supplement. Preserve existing help-only/read-only boundaries.


## v0.6 统一无限画布使用帮助

若用户问如何从 Grilling 访谈到证据图、研究路线及科研 Milestone 统一导航：解释新版 research/canvas/unified.html 与旧版 index.html 的区别；如用户明确要求生成，才运行 scripts/canvas_lifecycle.py PROJECT_ROOT generate --confirm；否则先从自然对话开始。统一画布支持节点查看、布局与连线草案；真正语义修改必须经本机 protected preview/queue/terminal approve，离线不可直接写回。用户回答确认不等于科学证据。Codex/DeepSeek 的 SessionRef 是来源元数据，不是历史聊天内容自动导入。参考主 Skill references/unified-canvas-v06.md。

## v0.6.1 Conversation-first 使用帮助（开发版）

不必预先打开 HTML。用户可以先描述研究问题，Agent 在已有结构化科研关系、竞争假设或确认的访谈回答时建议首图。先用只读 status/preview 检查，不因解释功能而初始化项目或写入偏好。用户选择生成、暂缓、关闭主动建议或仅预览；后续同步更新另行授权。新独立会话重新加载主 Skill 和同一项目，不承诺自动激活或后台更新；离线网页重建后需手动重新加载。详见主 Skill references/canvas-lifecycle-v061.md。

## v0.7 科研思路演化（开发版）

用户说“先记一下”“回到以前的思路”“另开一路”“借用失败方案的局部”时，介绍 Scratchpad、Checkpoint、语义差异、Fork 和两阶段回收；不要直接还原旧状态或执行。需要操作时切换主 Skill，先预览具体科研变更并等待用户确认。焦点选择与科研审批是不同的操作，详见 references/research-evolution-v07.md。

## v0.9.2 工作区与恢复帮助
直接画布无需 Grilling；引导用户使用主 Skill 的 workspace_blueprint.py PROJECT_ROOT open。状态、分组、删除与隔离仅操作画布元数据，不修改引用文件。需要恢复时先建议只读 workspace_hierarchy.py PROJECT_ROOT doctor / checkpoints，解释预览和明确确认的 restore/repair；不要替用户直接执行。升级使用新版完整源码中的 install_harness.py upgrade，先预览再 --apply；区分安装哈希验证和实际客户端激活。详见主 Skill references/hierarchical-workspace-v09.md。
