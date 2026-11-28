# Research Navigator · Session Handoff

> 只写与下次会话有关的摘要，不复制完整 JSON 状态。

- 项目根目录：`<path>`
- 上次会话日期：`<date>`
- 当前焦点模块：`<module>`
- 当前研究问题及实体 ID：`<question> / <ID>`
- 新确认的用户决定：`<item IDs / decision IDs>`
- 等待用户回答的 frontier：`<2–5 independent questions>`
- 未经验证的关键主张：`<IDs + required action>`
- 阻塞/归档的方案：`<IDs + reasons>`
- 下一步工具命令/动作：`<command>`
- 离线看板（如已实际生成）：`research/dashboard/index.html` / `research/canvas/unified.html`；不要假设新项目已有 HTML。

## v0.4.1 Grilling 访谈恢复补充

- 持久访谈状态路径：`research/interviews/current.json`（如尚未显式开始则不存在）
- 访谈 ID、状态、修订、待回答问题：用 `python scripts/interview.py PROJECT_ROOT handoff` **只读**取得，不复制整个聊天记录。
- 新的 Codex Session 必须显式调用 Research Navigator 或依赖用户主动安装的项目 `AGENTS.md` 引导；不会自动继承原会话的 Skill 激活。
- 若状态是 `completed`：普通科研对话继续，不自动恢复密集 Grilling。

## v0.6.1 Canvas 生命周期恢复

- 重新加载 Skill 后，执行 `python scripts/canvas_lifecycle.py PROJECT_ROOT status`；读取项目级偏好、上次建议指纹、当前修订及已核验快照。不要从聊天摘要推断授权。
- 尚未生成时继续对话；仅在 should_offer 为 true 时建议。已提出但未获回复，不重复询问；暂缓后等结构实质变化；never 保留手动生成入口。
- 已有画布也要区分 fresh/stale/legacy-classic-only/legacy-untracked/regeneration-failed；生成成功不等于浏览器已刷新。仅根据用户已批准的策略同步重建。

## v0.7 科研演化恢复

- 只读检查 `research_workspace.py PROJECT_ROOT status`，恢复当前焦点、检查点、谱系和草稿数量；按需要读取 `research_scratchpad.py PROJECT_ROOT list` 及指定检查点。
- 不从摘要推断历史批准。科研回退、修订、Fork、Cherry-pick 和 Recombine 先预览并取得具体确认；过期摘要必须重新预览。
- 原科研状态、实验记录和归档仍为权威；焦点只影响展示，浏览器离线快照需重载。
