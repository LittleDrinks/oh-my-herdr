# 通用软件开发与 GitHub 托管交付规范

本文件定义面向软件工程仓库的规格拆分、并行 Worktree 实施、独立代码审查与 Issue/PR 交付流程；Herdr 后台标签页与无超时长阻塞调度细则遵循全局 `$herdr` 技能，项目专属技术栈、目录与领域约束见仓库根目录 `AGENTS.md`。

## 1. 角色分工与调度铁律
- **主会话职责**：核对需求规格与 Issue 契约（`to-spec` / `to-tickets` 确认关卡留给用户）、分配并行 Worktree、派发实施与独立审查、等待 CI 并按授权发布评论或合并 PR。
- **模板渲染与文档（`prompts/shared/` 软链至中央仓库 `prompts/dev/`）**：业务仓可在同一 `prompts/` 目录下新建项目私有 `prompts/*.j2`。首次派单通过零依赖 `python3 prompts/shared/render.py <role> --goal "..." [--files ...]` 直接管道传入：
  - `implementer`（`implementer.j2`）：在指定分支/worktree 按接缝优先垂直切片 TDD 实现并提交，跑通全套检查。
  - `reviewer`（`reviewer.j2`）：无引导独立完成 Standards 与 Spec 双轴审查（禁传 `--background` 与预设核查清单），唯一输出 `PASS/FAIL`。
  - 交付模板：`prompts/shared/issue.md`、`prompts/shared/issue-comment.md`、`prompts/shared/pr.md`。
- **极简传参、常驻标签页与 60s 自愈长阻塞**：
  - 所有 CLI 调用只传必需参数，**严禁给构建、测试、CI 等待外包 `timeout <N>`**；`herdr` 等待**严禁传 `--until idle`**，主会话工具层**严禁设置 `NotificationTimeoutSeconds` 或 `schedule` 定时器**。
  - 子会话与长耗时命令运行在独立后台 `herdr tab`（`--no-focus`）中，统一采用全局 `$herdr` 技能规定的**单条后台 Shell 60s 重连自愈循环**静默阻塞等待，既防长连接漏唤醒，又保持全程 0 次中间模型唤醒与 0 条“继续等待”播报。
  - 单 Issue 返工闭环固定复用原 `implementer` 与原 `reviewer` 会话；Issue 交付关闭临时 tab 时同步执行 `codex archive <session_id>`。

## 2. Issue 准备与并行派发
1. **契约核对**：读取 `docs/agents/issue-tracker.md`（若仓库配置），确认目标 Issue 包含明确的目标行为、公开测试接缝（pre-agreed seams）、验收条件与前置依赖。存在未决产品取舍时交回用户确认（或用 `grill-with-docs` / `wayfinder` 澄清），不替用户拍板产品决策。
2. **并行调度**：按依赖拓扑（frontier）找出所有 blocker 已解除的 Issue；默认复用单个活动 checkout，多 Issue 确需并行且无共享环境冲突时各自建立独立 Git worktree 与分支并行派发。
3. **开工确认（BACKBRIEF）**：首次批量托管前向用户简短说明拟派发的 Issue 队列、未派发项原因、模型配置与交付终点（CI 通过待审，或自动合入）。

## 3. 实施、独立审查与返工闭环
1. **TDD 实施**：`implementer` 在约定公开接缝上按红→绿循环一次实现一个行为切片，真实业务入口验证通过并跑完仓库 lint / typecheck / test 后提交待审 commit。
2. **独立验收**：主会话将起始 commit、待审 commit、原 Issue 与规格交给独立 `reviewer` 会话审查。
3. **本轮汇报**：每轮独立审查结束后，对照实际 diff 按 `prompts/shared/issue-comment.md` 在对应 Issue 记录本轮结论、下一步、折叠式模块导读与固定完整 commit 链接（公开票据中严禁出现本机绝对路径、`localhost`、会话归因措辞或内部凭据）。
4. **返工复核**：审查或 CI 未通过时，先基于官方文档或源码查明根因，再用 `FRAGO` 将具体修复要求与验证方式发回原 `implementer` 会话；累计两次独立验收失败时重新核对规格与边界，仅当多个行为确实可独立验收时才提请用户拆分。

## 4. 提交 PR、等待 CI 与合入
1. 按 `prompts/shared/pr.md` 创建或更新 PR，关联 `Closes #<编号>`，写清最终行为变化、模块导读与测试覆盖。
2. 阻塞等待当前提交的必需 CI 检查全部完成；CI 失败则回退到返工闭环修复并重跑审查与 CI。
3. 独立审查与必需 CI 全部通过后，按用户授权合入或交回 PR 链接等待合并，清理已合入的临时 worktree 并归档对应 Codex 会话。
