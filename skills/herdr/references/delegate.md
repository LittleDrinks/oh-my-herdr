# 任务委派与长阻塞等待协议（Mission Command）

## 1. 意图指挥原则

主代理决定**为什么做、验收终态（End state）是什么、哪些边界不可越过**；子代理（worker / reviewer）负责勘察代码与日志现场、执行具体方法并交付可核验证据。确定性简单任务直接交代目标、涉及路径与验收命令；复杂或不确定性高的任务采用下方结构化协议。

## 2. 派发、静默长等待与会话生命周期

1. **独立后台标签页**：每个活跃角色独占一个后台 `herdr tab`（`--cwd "$PWD" --env DISPLAY=none --no-focus`），软件开发并行任务按需配合 Git worktree，科研共享盘实验复用仓库主目录。
2. **单条 Shell 60s 自愈长阻塞，零中间唤醒**：
   - 多行任务用带引号的 heredoc 拼成单个字符串变量，在同一条后台命令内执行 `agent prompt ... --wait --timeout 60000 2>/dev/null || while ! herdr agent wait <worker> --timeout 60000 2>/dev/null; do herdr agent get <worker> >/dev/null || exit 1; done`。
   - **严禁传 `--until idle`**，主代理工具层**严禁设置 `NotificationTimeoutSeconds` 或建立 `schedule` 定时轮询**。60s 重连与超时静默全部在单条后台 Shell 进程内完成，最终只返回 1 行干净终态 JSON。
3. **并发等待与结果回收**：
   - 需要并行等待多个在跑子任务时，在单条 Shell 命令内用 `for a in w1 w2; do while ! herdr agent wait "$a" --timeout 60000 2>/dev/null; do ...; done; done` 一次性静默等齐。
   - 等待返回后执行 `herdr agent get` 与 `herdr agent read --source recent-unwrapped --lines 120` 核验交付物与证据。
4. **同任务复用与完结归档**：
   - 同一任务的返工与复审固定复用原 worker 与原 reviewer 会话（用 `FRAGO` 增量下达变更），避免新开会话丢失上下文；开启全新任务或单会话超过 4–5 轮严重膨胀时再换新会话，`reviewer` 绝不跨任务复用。
   - 任务验收完结、关闭临时 `herdr tab` 时，立即执行 `codex archive <session_id>` 归档本次任务创建的 Codex 会话。

## 3. 结构化交互模板（复杂任务按需选用）

### MISSION：下达意图

```text
MISSION: <一句话任务>
Purpose: <解决什么问题>
End state: <完成时可观察、可验收的结果与指标>
Guidance & Boundaries:
- Priority: <取舍优先级>
- Preserves: <只读边界、严禁改动或严禁传参的红线>
- Escalates: <哪些新发现需要停下交回主代理拍板>
Pointers: <AGENTS.md、角色规范、关键代码/日志路径>
Handoff: <要求返回的证据、检查命令结果或产物路径>
```

### FRAGO：同会话增量修正（返工 / 复审）

```text
FRAGO
Intent unchanged: <保持不变的目标与验收终态>
Delta: <审查发现的具体问题、新增事实或调整后的约束>
Verify: <对应的回归检查与复验要求>
```

### SITREP / RESULT：子代理交回格式

遇到超出授权的前提失效时返回 `SITREP`（新事实、影响、建议）；正常完结或阻塞时返回：

```text
RESULT
status: complete | decision_required | blocked
evidence: <改动文件、测试/探针关键数值、提交或产物路径>
limits: <未验证范围或残余风险，无则写 none>
```
