# Pi Profile

启动前先明确指定模型（必要时指定 provider），不使用默认模型：

```bash
herdr [--session <s >] agent start <agent-name> --kind pi --pane <pane-id> -- --model <model>
```

需要指定服务商时追加 `--provider <provider>`。
