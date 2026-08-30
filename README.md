# Oh My Herdr

一个通过 Herdr tab 调度顶层 CLI agent 的 Codex skill。它使用 mission
command、显式 profile、原生 session handoff 和 single-flight wait。

## 安装

```bash
git clone https://github.com/LittleDrinks/oh-my-herdr.git
mkdir -p "${CODEX_HOME:-$HOME/.codex}/skills"
cp -a oh-my-herdr "${CODEX_HOME:-$HOME/.codex}/skills/oh-my-herdr"
```

调用：

```text
$oh-my-herdr
```

## 依赖

- `$herdr` skill
- `HERDR_ENV=1`
- `herdr` on `PATH`
- Codex、Kimi 或 Pi CLI

## 核心规则

- 每个顶层 worker 使用新的 Herdr tab。
- 启动时必须明确选择 `codex`、`kimi` 或 `pi` profile。
- pane ID 只作为 transport handle；原生 CLI session ID 才是持久 handoff。
- 等待使用单个 `herdr agent wait <pane-id>`，不增加 timeout 或轮询。
- mission 通过 `SITREP` 反馈态势，通过 `FRAGO` 调整命令。
- 同一目的和 end state 的后续调整复用原生 session。
- 不创建额外的 run ID、transcript store 或隐式导出目录。

## 文件

- `SKILL.md`：调度协议和不变量。
- `profiles/`：各 CLI 的启动与已验证故障处理。
- `references/mission-protocol.md`：`MISSION`、`BACKBRIEF`、`SITREP`、
  `FRAGO` 和 `RESULT` 消息形式。
