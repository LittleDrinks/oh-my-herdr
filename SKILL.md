---
name: herdr-orchestrator
description: 用 Herdr CLI 协调可见 worker pane。适合主 agent 只做 orchestrator，把实现、验证、review、提交准备交给 worker；尤其适合需要拆分任务、长等待 agent 状态、复核 handoff、控制 worker 边界、避免 orchestrator 直接改代码或做 Git/GitHub 写操作的任务。
---

# Herdr Orchestrator

先加载并遵守 `$herdr` skill。本 skill 不包装 Herdr CLI，只规定多 agent 协作协议。

## 边界

- Herdr 管 pane、tab、layout、agent status、wait、read、run。
- Orchestrator 拆任务、开 pane、发 prompt、等待、读 handoff、汇总风险。
- Worker 只做一个窄任务，必须写 handoff，并以 `DONE <role>` 结束。
- Orchestrator 不直接编辑文件，不跑项目测试/构建，不做 Git/GitHub 写操作。
- Worker 默认禁止 commit、push、PR、merge、关闭 issue。用户明确授权才例外。

## 不变量

- 新任务开新 worker pane，不复用旧 transcript。
- 完整消息和命令用 `herdr pane run` 发送；只有真实按键才用 `send-keys`。
- Handoff 是热路径。Transcript 只用于复核、debug、审计。
- `agent_status` 只是唤醒信号。wait 返回后必须 `pane list`、`pane read`、读 handoff。
- 禁止短 timeout 轮询。高频轮询没有收益，只会浪费主 agent 上下文和唤醒次数。等待 worker 时直接派发长 blocking wait，默认 30 分钟。
- worker 真实完成后，默认读取 handoff，然后关闭 pane。

## Coding Gate

前面的任务怎么编排都可以。只要 worker 产生代码、测试、配置、构建脚本、迁移、资源文件等项目改动，就必须接一个独立 review/verify worker。

Review worker 必须：

- 使用新的 pane 和独立 transcript。
- 不信任 implement handoff，必须自己看 `git status`、`git diff`、测试结果和 handoff。
- 检查是否符合用户请求、是否越界、是否有未验证 claim、是否需要更多测试。
- 写 review handoff。未 pass 前，orchestrator 不能汇报任务完成。

## Operator Profile

模型和额度偏好不写死在 skill 里。可选本地 profile：

```text
profiles/profile.md
profiles/*.local.md
```

只提交 `profiles/profile.example.md`。profile 只表达当前 agent/model/cost/risk 偏好；用户本轮指令优先于 profile，profile 优先于默认策略。

## Task Kits

`workflows/<name>/` 只是可选 task kit，不是流程控制器。里面可以放 prompt 片段、worker 说明、handoff 模板、检查清单。不要要求 worker 走固定 node graph，也不要用 `next` 做状态机校验。

拉起 worker 时，只放当前任务需要的 kit 内容，不要把所有资料塞进 prompt。

## Session

每轮 orchestration 先建 session 目录：

```bash
SESSION=${SESSION:-$(date +%Y%m%d-%H%M%S)}
RUN_DIR=/tmp/herdr-orchestrator/$SESSION
mkdir -p "$RUN_DIR"
```

常用路径：

```bash
ROLE=<role>
PROMPT="$RUN_DIR/$ROLE.prompt.md"
HANDOFF="$RUN_DIR/$ROLE-handoff.md"
```

## Pane

先看现场，避免 pane 堆积：

```bash
herdr pane list
herdr agent list
```

默认最多 5 个 pane：左侧 orchestrator 1 个，右侧最多 4 个 worker。完成、idle 且不再需要的 worker 可以关闭：

```bash
herdr pane close <pane_id>
```

推荐布局：左侧 1/3 orchestrator，右侧 2/3 worker。创建时保存 pane id，不要从当前 focus 随手 split。

```bash
MAIN=$(herdr pane current | python3 -c 'import sys,json; print(json.load(sys.stdin)["result"]["pane"]["pane_id"])')

W1=$(herdr pane split "$MAIN" --direction right --ratio 0.33 --no-focus \
  | python3 -c 'import sys,json; print(json.load(sys.stdin)["result"]["pane"]["pane_id"])')

W3=$(herdr pane split "$W1" --direction right --ratio 0.5 --no-focus \
  | python3 -c 'import sys,json; print(json.load(sys.stdin)["result"]["pane"]["pane_id"])')

W2=$(herdr pane split "$W1" --direction down --ratio 0.5 --no-focus \
  | python3 -c 'import sys,json; print(json.load(sys.stdin)["result"]["pane"]["pane_id"])')

W4=$(herdr pane split "$W3" --direction down --ratio 0.5 --no-focus \
  | python3 -c 'import sys,json; print(json.load(sys.stdin)["result"]["pane"]["pane_id"])')
```

增长顺序是 `W1 -> W3 -> W2 -> W4`：

```text
MAIN | W1 | W3
     | W2 | W4
```

已经有 worker 在跑时，不强行重排整棵树；只做必要 resize：

```bash
herdr pane resize --pane "$MAIN" --direction left --amount 0.1
herdr pane layout --pane "$MAIN"
```

## 启动 Worker

先在 worker pane 启动 agent，再发送 prompt。

```bash
# Codex
herdr pane run "$W1" "codex -C $PWD -s danger-full-access -a never"

# Kimi
herdr pane run "$W1" "kimi --auto"
sleep 3
herdr pane read "$W1" --source recent-unwrapped --lines 120
herdr wait agent-status "$W1" --status idle --timeout 60000 || true
herdr pane read "$W1" --source recent-unwrapped --lines 120
herdr pane run "$W1" "/swarm"
```

`sleep 3` 只是快速观察，不是 readiness 协议。若屏幕还在选模型、信任确认或权限选择，先处理交互，再发正式 prompt。

发送 prompt：

```bash
herdr pane run "$W1" "$(cat "$PROMPT")" && sleep 3 && herdr pane read "$W1" --source recent-unwrapped --lines 120
```

## Worker Prompt

每个 prompt 至少写清：

- role 和唯一任务
- 成功、失败、block 的判定
- 允许文件/目录
- 禁止动作，尤其是 Git/GitHub 写操作
- 允许运行的检查命令
- handoff 路径
- 必须输出 `DONE <role>`

编码任务还要写清：完成后不是终点，必须交给独立 review/verify。

## Long Watch

等待多个 worker 时，直接用一个长 blocking wait。`--timeout` 单位是毫秒。

不要写短 timeout 循环，也不要频繁 `pane read`。worker 没有状态变化时，主 agent 不需要醒来；让 Herdr 阻塞等待即可。

```bash
herdr pane list

bash -lc '
trap "jobs -pr | xargs -r kill 2>/dev/null || true" EXIT
for pane in "$@"; do
  [ -n "$pane" ] || continue
  for st in idle blocked done unknown; do
    (
      herdr wait agent-status "$pane" --status "$st" --timeout 1800000 >/dev/null &&
      printf "%s %s\n" "$pane" "$st"
    ) &
  done
done
wait -n
' bash "$W1" "$W2" "$W3" "$W4"
```

返回后立刻复核：

```bash
herdr pane list
herdr pane read "<pane_id>" --source recent-unwrapped --lines 200
test -f "$HANDOFF" && cat "$HANDOFF"
```

状态处理：

- `done`：读屏幕和 handoff，确认 `DONE <role>`，再关闭 pane。
- `blocked`：读 blocker 和 handoff，汇报给用户。
- `unknown`：读屏判断是启动失败、未识别 TUI，还是普通 shell。
- `idle`：不能直接当完成。若仍有输出、子任务、进度条、swarm worker 或后台任务，继续长 wait。

需要确认 worker 确实工作过时，先等 `working`：

```bash
herdr wait agent-status "$W1" --status working --timeout 30000 || true
```

## Handoff

Handoff 是给下一个 agent 和主 agent 读的短文档，不是数据库。

```markdown
---
worker: implement
pane_id: <pane_id>
status: pass
suggested_next: review
confidence: medium
started_at: 2026-06-22T12:00:00+08:00
finished_at: 2026-06-22T12:20:00+08:00
---

# Handoff: implement

## 结论
实现完成，建议独立 review。

## 改动
- ...

## Claims
- C1: ...
  Evidence: ...

## 验证
- command: result

## 风险
- ...

DONE implement
```

`status` 建议使用 `pass`、`fail`、`block`。`suggested_next` 只是建议，不是状态机。

Review handoff 还要写：

```markdown
## Review
- reviewed_diff: yes
- reviewed_handoff: <path>
- tests_checked: ...
- verdict: pass | fail | block
```

## 汇报

最终只写用户决策需要的信息：

- worker 状态
- handoff 路径
- review/verify 结论
- 精确验证命令和结果
- blocker 或风险
- 需要用户确认的动作
