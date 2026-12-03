# Kimi Profile

在已创建的空闲面板中带 `--yolo` 启动 Kimi 代理：

```bash
herdr [--session <s >] agent start <agent-name> --kind kimi --pane <pane-id> -- --yolo
```

## 已验证注意事项

- 首次进入新目录弹出 `Trust this folder?` 时，先确认信任该目录再发送正式任务（Kimi 会持久化记住该目录）。
- 模型名以 `kimi provider list` 实际注册名为准（如 `kimi-code/k3-256k`），不自造缩写别名。
- 向处于运行中的面板追加输入会暂存为草稿，确需立即发送时在 `herdr agent prompt` 后补发 `herdr agent send-keys <name> ctrl+s`。
