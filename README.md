# Oh My Herdr

个人通用 Agent 终端编排与双轨（科研 / 软件交付）协作工作流仓库，统一放置于 `/root/workspace/central/oh-my-herdr`。

## 目录结构

| 路径 | 用途 |
|---|---|
| [skills/herdr/SKILL.md](skills/herdr/SKILL.md) | 定制版 `$herdr` 技能：合并 Herdr `0.9.5` 操作原语、Mission Command 委派协议与 CLI profiles，移除短 `--timeout` 反例，统一无超时原生长阻塞等待、常驻标签页解耦运行与 `codex archive` 归档 |
| [prompts/render.py](prompts/render.py) | 零第三方依赖 `.j2` 渲染器（纯 `python3` 直跑输出 stdout，优先解析业务仓本地 `prompts/<role>.j2`，回退 `prompts/shared/<role>.j2`；对 `reviewer` 强制拦截 `--background` 防锚定） |
| [prompts/research/](prompts/research/) | 科研实验工作流：`AGENTS.research.md`、`render.py` + `{analyst,planner,implementer,reviewer,writer}.j2` |
| [prompts/dev/](prompts/dev/) | 软件工程与 GitHub 交付工作流：`AGENTS.dev.md`、`render.py` + `{implementer,reviewer}.j2` + `{issue,issue-comment,pr}.md` |

## 原生软链接入（无需安装脚本）

```bash
# 1. 全局挂载定制版 herdr 技能
ln -snf /root/workspace/central/oh-my-herdr/skills/herdr ~/.agents/skills/herdr

# 2. 在业务仓库内挂载对应工作流（同级保留业务仓私有 prompts/*.md）与中央目录快捷入口
mkdir -p <repo>/prompts
ln -snf /root/workspace/central/oh-my-herdr/prompts/research <repo>/prompts/shared   # 或 prompts/dev
ln -snf /root/workspace/central <repo>/.central                                      # 加入 .gitignore
```
