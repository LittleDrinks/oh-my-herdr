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

## 设计哲学：mission command

`oh-my-herdr` 借用 mission command，不是为了给 agent 套一层军事术语，
而是为了处理一个真实的组织问题：parent 拥有更完整的战略背景，却
无法预先编排所有执行细节；worker 更接近代码、工具和现场证据，却不应
擅自重定义任务。因此本 skill 把 **command** 与 **control** 分开：
command 设定意图、权限和风险，control 通过对行动效果的反馈来修正
判断。这与美国海军陆战队对 command and control 的区分一致：前者
是权威与决策的行使，后者是关于行动效果的持续反馈。[^mcdp6]

### Parent 的责任

Parent 不是把自己猜测的最佳路线改写成 requirement list，而是负责：

- 说清 `Purpose`、`End state` 和少量不可牺牲的 `Essential effects`；
- 排定优先级，界定风险边界、保留决策和必须升级的情形；
- 把责任与权限配对，并提供完成任务所需的上下文、工具和支持；
- 根据反馈保持、调整或终止任务，并对授权范围内的后果负最终责任。

美国空军的 mission command doctrine 把 commander's intent 定义为对
目的、期望终局、必须完成之事以及约束和风险的表达；它应当留下
subordinate 能够自行决定的“如何做”。[^afdp11] 这也意味着 parent 不应用
事后结果反推 worker 当时是否正确；更合理的尺度是，行动是否符合
当时的 intent、风险边界和可用证据。澳大利亚陆军的实务讨论也强调：
如果 subordinate 在 intent 内做决定却得到了不利结果，commander 应为这种
受约束的主动性提供支持，而不是用结果偏差惩罚它。[^aarc]

### Worker 的责任

Worker 拥有战术层面：它建立现场理解，选择实现形状和执行顺序，检验
mission 中的假设，并在原指令已不适合现实时继续追求上级意图。
这种 disciplined initiative 不是无限自由：worker 不能重定义 purpose、
突破风险边界，或代替 parent 做保留的产品、架构和安全决策。它应将
新事实、失效假设和决策需求通过 `SITREP` 反馈，而不是为了继续执行
而自行发明政策。

授权只会创造自主行动的空间，不会自动创造能力、共享理解、信任或创造力。
MCDP 6 明确指出，默契需要共同的专业文化和反复实践，并不会因为
一道命令自动形成。[^mcdp6] 一项针对挪威国土防卫队的实证研究也发现，
mission command 对自主动机的作用是通过对自主需求的满足间接发生的，
而不是一个由“下放权限”直接触发的效果。[^knevelsrud] 因此本 skill 依赖
repo doctrine、context pointers、合适的 profile 和客观反馈回路，而不是
仅仅要求 worker “更有创造力”。

### 指挥方式取决于任务

Mission command 不是普适的 prompt 风格。官方 doctrine 同样保留了 detailed
command 的位置：当任务是技术性、程序性的，或者一致性比现场适应更重要时，
精确步骤往往更合适；当未知较大、需要判断和适应时，才使用 mission
order。[^mcdp6][^afdp11]

| 任务特征 | 默认指挥方式 |
| --- | --- |
| 探索、架构判断、初始 implementation、调查型 review | Mission order：规定 intent、效果、权限和风险，由 worker 选择路线 |
| 已确认 finding、机械迁移、固定 runbook、必须统一执行的操作 | Detailed command：给出精确步骤和验收清单 |

当 worker 尚不具备必要能力或上下文时，正确的做法是增加 support、
缩小权限或改用更精确的指令，而不是给出一道模糊 mission 后放任不管。

### 反馈闭环

```text
MISSION -> BACKBRIEF -> execution -> SITREP -> (FRAGO -> execution)* -> RESULT
```

- `MISSION` 表达 intent、权限、风险、支持和 handoff；
- `BACKBRIEF` 让 worker 把命令转化为自己的行动理解，用来暴露误解，不默认形成停工审批点；
- `SITREP` 报告改变了判断的事实、假设、风险和证据；
- `FRAGO` 只修改已变化的命令，未明说改变的 intent 保持不变；
- `RESULT` 返回结束状态、证据、适应性改动和剩余边界，但不代替独立 review。

在这个设计中，Herdr 是 communications transport；命令、态势和结果留在原生
CLI session 中。`herdr agent wait` 只负责等待一次 worker 行动结束，
不承担额外的编排、轮询或 transcript store 职责。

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

## 参考资料

[^mcdp6]: United States Marine Corps, [*MCDP 6: Command and Control*, Change 1](https://www.marines.mil/News/Publications/MCPEL/Electronic-Library-Display/Article/898678/mcdp-6/), 2018，见 “The Nature of Command and Control” 与 “Mission Command and Control”（[原文 PDF](https://www.marines.mil/Portals/1/Publications/MCDP%206.pdf)）。
[^afdp11]: Department of the Air Force, [*AFDP 1-1: Mission Command*](https://www.doctrine.af.mil/Operational-Level-Doctrine/AFDP-1-1-Mission-Command/), 14 August 2023，见 pp. 8-14（[原文 PDF](https://www.doctrine.af.mil/Portals/61/documents/AFDP_1-1/AFDP%201-1%20Mission%20Command.pdf)）。
[^aarc]: Roger Noble, [“The Essential Thing: Mission Command and its Practical Application”](https://researchcentre.army.gov.au/library/australian-army-journal-aaj/volume-3-number-3/essential-thing-mission-command-and-its-practical-application), *Australian Army Journal*, vol. 3, no. 3, 1 October 2006。
[^knevelsrud]: Hans-Christian Knevelsrud, Henrik Ottesen Sørlie, and Sigmund Valaker, [“Mission command: A self-determination theory perspective”](https://doi.org/10.1080/08995605.2023.2252718), *Military Psychology* 36(6), pp. 672-688, 2024.
