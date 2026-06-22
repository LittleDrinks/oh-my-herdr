# Herdr Orchestrator

一个轻量 Codex skill，用 Herdr CLI 协调可见 worker pane。

它不包装 Herdr，也不提供脚本。`$herdr` 负责 pane、agent、wait、read、run；本 skill 只规定协作协议：worker 边界、handoff、编码后的独立 review gate，以及需要用户确认的 Git/GitHub 动作。

## 安装

```bash
mkdir -p "${CODEX_HOME:-$HOME/.codex}/skills"
cp -a herdr-orchestrator "${CODEX_HOME:-$HOME/.codex}/skills/herdr-orchestrator"
```

调用：

```text
$herdr-orchestrator
```

## 依赖

- `$herdr` skill
- `HERDR_ENV=1`
- `herdr` on `PATH`
- 你想用的 worker agent，例如 Codex 或 Kimi

## 核心规则

- Orchestrator 只拆任务、开 pane、发 prompt、等待、读 handoff、汇总风险。
- Worker 只做一个窄任务，写 handoff，并以 `DONE <role>` 结束。
- Orchestrator 不直接改文件，不跑项目测试/构建，不做 Git/GitHub 写操作。
- Worker 默认禁止 commit、push、PR、merge、关闭 issue。
- 只要 worker 产生编码改动，就必须接一个独立 review/verify worker。
- Handoff 是热路径；pane transcript 只用于复核、debug、审计。
- 等待 worker 用长 blocking wait，不做高频轮询。

## 文件

- `SKILL.md`：主协议和 Herdr CLI recipe。
- `profiles/profile.example.md`：本地偏好模板。
- `profiles/profile.md`：你的私有 agent/model/额度偏好，已被 git ignore。
- `.codex/skills/humanizer-zh/`：项目内中文去 AI 味写作 skill。

## 本地 Profile

创建自己的 profile：

```bash
cp profiles/profile.example.md profiles/profile.md
```

profile 只写偏好，不写协议。用户本轮指令和 `SKILL.md` 的硬规则永远优先。
