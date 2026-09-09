# Oh My Herdr

我的工作入口：选择 CLI 和 workflow，通过 Herdr 派工、审查、交付。

## 使用

安装 Herdr、`$herdr` skill 和所选 CLI，在 Herdr 中调用 `$oh-my-herdr`。

```bash
git clone https://github.com/LittleDrinks/oh-my-herdr.git
mkdir -p "${CODEX_HOME:-$HOME/.codex}/skills"
cp -a oh-my-herdr "${CODEX_HOME:-$HOME/.codex}/skills/oh-my-herdr"
```

## 维护什么

| 文件 | 用途 |
| --- | --- |
| [SKILL.md](SKILL.md) | 选择并加载流程 |
| [delegate.md](delegate.md) | 放权、任务协议、长等待与交接 |
| `profiles/` | CLI 启动配置与使用经验 |
| `workflows/` | 实施、审查、返工与交付顺序 |
| `template/` | [Issue 正文](template/issue.md)、[Issue 评论](template/issue-comment.md)、[PR 正文](template/pr.md) |

`agents/openai.yaml` 是 skill 的界面配置。`research/` 保存本地研究资料，已加入 Git 忽略。

增加 workflow 时，在 frontmatter 写 `name` 和适用条件 `description`，正文写执行顺序与完成条件。保留一个 `default: true`，用于未匹配的交付任务。汇报写作规则由 [GitHub workflow](workflows/github.md) 维护。

## 参考

- [Understanding mission command · U.S. Army](https://www.army.mil/article/106872/understanding_mission_command)：mission orders 与 disciplined initiative。
- [Mission Command · Army University Press](https://www.armyupress.army.mil/Journals/NCO-Journal/Archives/2020/May/Mission-Command/)：用指挥意图指导下级自主行动。

模板参考：[case-library #116 第二轮代码导读](https://github.com/LittleDrinks/case-library/issues/116#issuecomment-5554064779)、[#232 交付与实测记录](https://github.com/LittleDrinks/case-library/issues/232)、[PR #243](https://github.com/LittleDrinks/case-library/pull/243)、[PR #240](https://github.com/LittleDrinks/case-library/pull/240)。
