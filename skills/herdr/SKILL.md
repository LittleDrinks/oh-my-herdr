---
name: herdr
description: "通过 Herdr 终端编排子代理与后台长任务：创建后台标签页、启动与复用 CLI 代理、投递任务并执行 60s 自愈长阻塞等待、在常驻面板解耦运行长耗时命令、回收结果并归档完结会话。用户提及 Herdr、项目 AGENTS.md 指定 Herdr 会话或需要派发子代理与后台长任务时使用。"
---

# Herdr 调度与自愈长阻塞编排（个人定制版）

本技能合并 Herdr `0.9.5` 操作原语与零轮询委派协议。完整布局、跨机器转发、滚动缓冲与安全细节见 [references/cli-primitives.md](references/cli-primitives.md)；复杂多轮任务契约（`MISSION / FRAGO / RESULT`）见 [references/delegate.md](references/delegate.md)；各 CLI 启动参数见 `profiles/{codex,kimi,pi}.md`。

## 1. 会话上下文定位

- 当当前进程已在 Herdr 面板内运行（`HERDR_ENV=1`）时，直接调用 `herdr` 操作当前会话。
- 当项目 `AGENTS.md` 显式指定了命名会话（如 `herdr --session mopd`）时，全程携带该 `--session <name>` 前缀；未设置 `HERDR_ENV=1` 且项目未指定 `--session` 时，先向用户确认目标会话名。
- 所有控制命令默认返回 JSON，直接解析返回字段中的 `tab_id`、`pane_id` 与状态，不靠侧边栏顺序猜测 ID。

## 2. 四条硬性执行纪律（防误杀、防漏唤醒、禁轮询）

1. **禁止给业务命令套超时，禁止传 `--until idle` 或 `NotificationTimeoutSeconds`**：
   - 真实训练、评测、融合、构建命令**严禁外包 `timeout <N>` 或短超时参数**。
   - 调用 `herdr agent wait` 时**严禁传 `--until idle`**（省去 `--until` 才能同时捕获后台未聚焦标签页的 `done`、`idle` 与 `blocked` 三种终态）。
   - 主代理工具层（如 `agy` `run_command`）**严禁设置 `NotificationTimeoutSeconds` 或建立 `schedule` 定时器**，防止中途唤醒大模型产生无效播报。
2. **用单条 Shell 内部 60s 重连循环规避长连接漏唤醒**：Herdr `0.9.5` 的单条长连接 `wait` 挂起数十分钟后偶发漏掉状态变更推送，而新发起一次 `agent wait` / `pane wait-output` 会立即检查实时状态并在 `0.15s` 内返回。因此所有等待统一写成**单条后台命令内的 `60000ms` 自愈循环**（见第 3、4 节），既免疫漏唤醒，又保持全程 **0 次大模型中间轮次、0 条等待废话**。
3. **长耗时任务进独立后台标签页解耦运行**：训练、评测、融合、全量构建等长任务一律在独立后台标签页（`herdr tab create --label <name> --cwd "$PWD" --env DISPLAY=none --no-focus`）内用 `herdr pane run` 启动，与主代理单次工具调用生命周期彻底解耦。
4. **同任务复用，完结即归档**：单个任务的“实现 ↔ 审查”闭环内固定复用同一个实施者会话和同一个审查者会话；任务彻底完结关闭临时标签页时，同步执行 `codex archive <session_id>` 归档本次新建的 Codex 会话。

## 3. 子代理标准操作流（零中间唤醒、60s 自愈）

```bash
# 1. 创建后台标签页并读取返回的 root_pane.pane_id
herdr [--session <s>] tab create --label impl-task --cwd "$PWD" --env DISPLAY=none --no-focus

# 2. 在该面板启动目标 CLI 代理（原生参数放在 -- 之后）
herdr [--session <s>] agent start impl-task --kind codex --pane <pane-id> -- -m gpt-6.2-sol -c model_reasoning_effort=high

# 3. 用带引号 heredoc 投递任务，并在同一条命令内执行 60s 重连自愈阻塞等待（不传 --until，不设 NotificationTimeoutSeconds）
prompt=$(cat <<'EOF'
先读 AGENTS.md 与 prompts/shared/implementer.md。
...
EOF
)
herdr [--session <s>] agent prompt impl-task "$prompt" --wait --timeout 60000 2>/dev/null || {
  while ! herdr [--session <s>] agent wait impl-task --timeout 60000 2>/dev/null; do
    herdr [--session <s>] agent get impl-task >/dev/null || exit 1
  done
}

# 4. 终态退出唤醒后读取状态与结果
herdr [--session <s>] agent get impl-task
herdr [--session <s>] agent read impl-task --source recent-unwrapped --lines 120
```

- 单独等待一个或多个已在跑的子代理时，同样合并为一条自愈阻塞命令（全程只唤醒主代理 1 次）：
  ```bash
  for a in worker-a worker-b; do
    while ! herdr [--session <s>] agent wait "$a" --timeout 60000 2>/dev/null; do
      herdr [--session <s>] agent get "$a" >/dev/null || exit 1
    done
  done
  ```
- 等待退出后若 `agent get` 显示状态为 `blocked` 或未开始执行，先读屏核实现场再处理，不盲目重发同一条 prompt。

## 4. 普通长耗时命令标准操作流（训练 / 评测 / 构建）

```bash
# 1. 新建独立后台标签页，拿到 pane_id
herdr [--session <s>] tab create --label eval-run --cwd "$PWD" --env DISPLAY=none --no-focus

# 2. 投递命令并在末尾打印唯一退出标记（严禁给业务命令套 timeout）
herdr [--session <s>] pane run <pane-id> "<long-command>; printf '\n__HERDR_EXIT:%d__\n' \$?"

# 3. 单条命令内 60s 重连自愈等待退出标记（每次重连立即扫描最新屏幕缓冲）
while ! herdr [--session <s>] pane wait-output <pane-id> --match "__HERDR_EXIT:" --timeout 60000 2>/dev/null; do
  herdr [--session <s>] pane read <pane-id> --lines 1 >/dev/null || exit 1
done
herdr [--session <s>] pane read <pane-id> --source recent-unwrapped --lines 120
```
