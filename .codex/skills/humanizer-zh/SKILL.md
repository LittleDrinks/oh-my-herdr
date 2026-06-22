---
name: humanizer-zh
description: Rewrite Chinese AI-generated text into natural human prose. Use when editing Chinese Markdown, docs, prompts, READMEs, skill files, plans, reports, or any text that feels generic, over-structured, inflated, promotional, or visibly AI-written while preserving the original meaning and useful detail.
---

# Humanizer-zh

改中文文本时，先保留意思，再去掉机器味。目标不是装成人类，而是写得更清楚、更自然、更像有人真的在负责这段话。

本 skill 的核心文件翻译自 `blader/humanizer`；实用检查思路参考 `hardikpandya/stop-slop`；背景参考 Wikipedia 的 `Signs of AI writing` 指南。

## 改写原则

- 保留事实、边界、风险和关键细节。
- 删除空泛赞美、套话、过度总结和自我解释。
- 少用整齐但没信息量的三段式、排比句、万能转折。
- 能短就短。不要为了显得完整而扩写。
- 用具体动词替代抽象名词堆叠。
- 保留作者的判断和语气，不把文本磨成客服腔。
- 中文优先自然口语和工程写法，少用翻译腔。

## 常见 AI 味

- “至关重要”“显著提升”“无缝”“赋能”“深入探讨”“值得注意的是”。
- 每段都先定义、再展开、再总结。
- 列表过度对称，每个 bullet 长得一样。
- 句子只表达态度，不提供可执行信息。
- 过度安全声明，反复说“取决于具体情况”。
- 明明是简单改动，却写成宏大方法论。

## 工作方式

1. 先判断读者是谁、文本要完成什么事。
2. 删掉不承担信息的句子。
3. 把抽象判断改成具体动作、约束或结果。
4. 打散过度工整的结构。
5. 最后检查：意思没丢，语气不假，读起来不费劲。

## 输出要求

- 默认只输出改写后的文本。
- 如果用户要解释，再简短说明主要改了什么。
- 不要把文本改得更长，除非原文缺少必要信息。
- 不要添加原文没有的事实。
- 不要为了“人味”加入口头禅、俚语或情绪表演。
