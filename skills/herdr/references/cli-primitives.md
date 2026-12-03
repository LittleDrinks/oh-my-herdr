# Herdr 0.9.5 CLI 操作原语参考

本页保留 Herdr `0.9.5` 的布局、面板、代理状态机、跨机器转发与安全规范（已移除所有短 `--timeout` 反例）。实时子命令参数以 `herdr --help` 及 `herdr {agent|pane|workspace|tab|worktree|terminal|session|machine}` 输出为准；切勿无参裸跑 `herdr`（会直接拉起交互式 TUI），也切勿无参试探 `herdr workspace create` 等写操作命令。

## 1. 拓扑、面板与代理状态机

- **三层原语**：
  - `workspace` / `tab` / `pane` 组织终端位置（稳定公开句柄形如 `w1`、`w1:t1`、`w1:p1`，关闭后不复用；`pane move` 跨工作区移动后改用返回的新 `.result.move_result.pane.pane_id`）。
  - `pane` 命令控制原始 shell、普通长进程、输入与屏幕输出。
  - `agent` 命令控制面板内受识别的编程代理（接受唯一活跃代理名 `[a-z][a-z0-9_-]{0,31}` 或其所在 `pane_id`）。
- **生命周期状态**：
  - `idle` / `done`：代理已完成当前轮次、可接收新输入（CLI 按服务端已读状态区分二者；注意若代理内部自行派生了后台任务，需结合交付正文核实）。
  - `working`：正在执行当前轮次。
  - `blocked`：Herdr 识别到权限审批或提问交互界面，先 `agent read` 查看并请示用户，再用 `herdr agent send-keys <name> <esc|ctrl+c|...>` 处理。
  - `unknown`：存在代理进程但无法可靠判定状态，先读屏核实。
- **启动与等待细节**：
  - `agent start` 要求目标面板处于空闲交互式 shell 前台提示符下，确认代理就绪后才返回。
  - `agent prompt --wait` 从非 `working` 状态提交后，会在 5 秒内确认观察到 `working` 或 `blocked` 活动，默认匹配 `idle`、`done` 或 `blocked` 三种终态。**切勿传 `--until idle`**（后台未聚焦面板完结时可能处于 `done` 或 `blocked`，传 `--until idle` 会漏掉终态死等）。
  - **60s 重连规避长连接漏推送**：`herdr 0.9.5` 单次长连接 `agent wait` 运行近一小时后偶发漏掉边缘事件，而新发起的 `agent wait` 只要目标已处于终态会在 `0.15s` 内立即返回 `0`；统一使用 `SKILL.md` 中的 `while ! herdr agent wait <name> --timeout 60000 2>/dev/null` Shell 自愈循环（`2>/dev/null` 静默每分钟超时 JSON，保留内层 `agent get >/dev/null` 的真实错误 stderr），在工具内部静默重连对账，不唤醒外层大模型。

## 2. 状态发现与输出读取

```bash
herdr workspace list
herdr tab list --workspace "$HERDR_WORKSPACE_ID"
herdr pane list --workspace "$HERDR_WORKSPACE_ID"
herdr agent list
```

`pane read` 与 `agent read` 的 `--source` 选择：
- `recent-unwrapped`：合并软换行的最近输出，优先用于读取日志与代理回复正文（配合 `--lines 120` 或更大行数）。
- `visible`：当前渲染视口。
- `recent`：保留软换行的最近渲染输出。
- `detection`：用于代理状态检测的底部纯文本快照。

若长回复超出终端滚动缓冲，再让代理将结果写入仓库 `.cache/tmp/` 下的 Markdown 文件并只回传路径。

## 3. 已保存远程机器（`--machine`）

操作已保存的 SSH 远程机器配置时，全程使用相同的 `--machine <label-or-id>` 前缀（不与 `--session` 或 `--remote` 混用）：

```bash
herdr --machine <label-or-id> agent list
herdr --machine <label-or-id> pane list
herdr --machine <label-or-id> agent prompt <remote-agent-name> "汇报当前结果。" --wait
```

仅在用户明确要求时增删或启停 `herdr machine` 配置；连接异常先调 `herdr machine status <label-or-id> --json` 只读诊断，不盲目重放写操作。

## 4. 安全红线

- 后台任务一律加 `--no-focus`，保持用户当前焦点不变。
- 只关闭本次任务自己创建的临时 tab / pane / worktree，绝不关闭用户或其他会话创建的窗口，绝不执行 `herdr server stop` 或杀死 Herdr 主进程。
- `--trust-repository` 仅在用户明确确认仓库可信后按需使用。
