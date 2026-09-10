# 委派

## Mission command

主 agent 决定为什么做、做到什么程度、哪些决定留在上级；worker 负责调查现场、选择方法和完成任务。把目标、权限、资料和工具一起交给 worker，让它有条件发挥判断力。

End state 是可以验收的结果。路线可以变，意图保持连贯：worker 根据新事实自行调整，遇到需要上级决定的变化才交回。主 agent 通过结果与证据修正判断，给出下一步指引。

复杂任务用下面的协议。确定的操作直接交代步骤和验收要求。派工与汇报用中文，资料给指针。

## 派发与长等待

1. 沿用用户选定的 CLI，读取对应 `profiles/<profile>.md`；尚未选定时询问。操作使用 `$herdr`。
2. 每个 worker 独立 tab，不抢焦点。代码修改使用 Herdr worktree，核对基准并保留用户改动；同任务复用目录和原生会话。
3. 用 `herdr agent prompt <worker> "$prompt" --wait --timeout 1800000` 一次提交并等待最多半小时。多行 prompt 使用带引号的 heredoc，作为含真实换行的单个参数传入。
4. 每个半小时窗口内健康运行时静默阻塞。保留同一个工具等待句柄，yield 或上下文恢复后接回它；句柄丢失时先定位已有等待进程。每次提交只有一个等待者。
5. 结果返回后读取交付与关键证据；发生异常或证据矛盾时再查相关输出。Herdr 状态按 `$herdr` 处理，任务进展按 RESULT 和 workflow 判断。
6. 返工复用原生会话，交接时提供会话 ID、目录和分支。任务记录沿用 issue、原生会话与交付产物。worktree 留给用户；worker 的内部委派使用其 CLI 原生能力。

**长等待按半小时窗口持续。** 工具 yield 时继续同一个等待句柄；compact 后重读 workflow，再接回已有等待。多个任务分别保留等待句柄和检查时间，谁先返回就处理谁，其余继续等待。

每次等待超时后，确认原等待调用已结束，执行 `herdr agent get <worker>` 和 `herdr agent read <worker> --source recent-unwrapped --lines 120`，对照 MISSION 的目标、范围和当前阶段检查是否跑偏、停滞或等待输入。超时只结束等待，不代表 worker 失败或停止。

- 仍在正常工作：用 `herdr agent wait <worker> --timeout 1800000` 开始下一个半小时窗口，不重发任务。
- 已交付：读取 RESULT 与关键证据，按 workflow 推进。
- 偏离目标：按 `$herdr` 的交互方式安全纠偏，用 FRAGO 重申目标与边界。
- 阻塞或状态不明：按 `$herdr` 诊断后再决定下一步。

每个 worker 连续等待半小时就读屏检查一次，正常时静默续等；窗口内不反复轮询或催促。只有原等待调用结束后才建立下一次等待，保持每次提交只有一个等待者。读屏用于监督方向，验收仍以交付与证据为准。

## MISSION：交代意图

```text
MISSION: <任务>
Purpose: <为什么做>
End state: <完成时可观察、可验收的结果>
Essential effects: <必须实现的关键效果>
Guidance:
- Priority: <取舍时优先保证什么>
- Risk: <可以承担的风险与边界>
- Report: <哪些变化需要交回上级>
Authority:
- Owns: <可以自行决定什么>
- Escalates: <哪些决定留给上级>
- Preserves: <需要保持什么>
Support: <所需工具、权限和支持；内部委派配置与调用失败兜底>
Pointers: <issue、规范、代码入口>
Handoff: <提交、产物或审查结论>

先 BACKBRIEF，再继续执行。
```

按任务填写有用的字段。能力或资料不足时，补足支持或缩小任务。

## BACKBRIEF：检查理解

用一两句话说明将交付什么、首先检验的假设和上报条件，然后执行。需要先校准理解时，主 agent 指定 `BACKBRIEF ONLY`；worker 回述后结束本轮，等待 FRAGO。

## SITREP：交回变化

命中 Report 条件时，结束本轮并报告：

```text
SITREP: <新事实或失效假设>
Impact: <对目标、风险或路线的影响>
Recommendation: <建议>
```

授权内的调整继续执行，交付时说明。目标已经无法完成或需要保留决策时，返回对应 RESULT。

## FRAGO：调整指引

在同一会话中发送变化：

```text
FRAGO
Intent unchanged: <仍然有效的目的和 End state>
<变化的要求、授权或约束>
<对应的检查与交付>
```

复审附上修复 delta 和既有 findings。目的或 End state 改变时，在上级授权内建立新 MISSION；超出授权的决定交回上级。

## RESULT：交回成果

```text
RESULT
status: complete | decision_required | blocked
end_state_met: true | false
evidence: <提交、产物、检查结果>
adaptations: <路线调整与原因，或 none>
limits: <未验证部分与相反证据，或 none>
decision_required: <具体问题及依据，或 none>
followups: <不影响本次验收的后续工作，或 none>
```

`complete` 对应已达成且有证据的 End state；另外两种状态说明未达成的原因。主 agent 根据具体缺口追问，按 workflow 接入独立审查。
