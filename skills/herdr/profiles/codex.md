# Codex Profile

在已创建的空闲面板中交互式启动顶层 Codex 代理（原生参数置于 `--` 之后）：

```bash
herdr [--session <s >] agent start <agent-name> --kind codex --pane <pane-id> -- -m <model> -c model_reasoning_effort=<high|xhigh>
```

## 已验证注意事项

- **信任目录配置**：常驻项目目录提前加入 `~/.codex/config.toml` 的 `[projects."<abs-path>"] trust_level = "trusted"`，避免首次启动卡在目录信任交互框；临时目录若触发 `blocked`，先 `agent read` 确认再由用户授权或发送确认键。
- **跨目录只读/写入授权**：确需访问工作区外特定目录时显式传 `--add-dir <dir>`，不滥传无关参数。
- **完结归档**：临时 worker / reviewer 标签页关闭前，记录会话 ID 并执行 `codex archive <session_id>`，保持 `~/.codex/sessions/` 只留真实在跑会话。
