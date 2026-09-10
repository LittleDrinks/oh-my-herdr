---
name: oh-my-herdr
description: 选择个人工作流程，通过 Herdr 安排实施者和审查者，跟进结果并汇报交付。
---

输入：用户的任务、CLI 与模型偏好、workflow 偏好，调用失败兜底等执行要求。沿用当前对话和项目中的已有约定。

1. 读取 `workflows/*.md` 的 frontmatter。优先使用用户指定的流程，否则根据 `description` 匹配任务与项目约定；没有匹配项时使用 `default: true`。选定后读取该文件全文，确定从哪一步开始。
2. 加载 `$herdr` 和 [delegate.md](delegate.md)，读取实施者与审查者所选 CLI 对应的 `profiles/` 文件。Herdr 提供操作方法，delegate 规定派工与等待方式，profile 提供启动配置；缺少必要的 CLI 或模型选择时询问用户。
3. 完成所选 workflow 的开工前检查，再给出 BACKBRIEF：声明已加载 `$herdr` skill，交代所选 workflow、起始步骤、worker 与 reviewer 的 CLI 和模型配置、推进规划和安排理由。说明后执行；用户要求先确认方案时，等待确认。
4. 按 workflow 推进实施、审查、返工和交付。到达 workflow 的汇报步骤或触发条件时，主动读取其引用的 `template/` 文件并完成汇报，再进入下一步；无需用户提醒。
5. 每次 compact 后，重新读取当前所选 workflow 的全文和所有设计的 template 文件，确认正在执行的步骤后继续。
