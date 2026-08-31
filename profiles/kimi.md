# Kimi profile

Always start the top-level worker interactively with yolo enabled:

`herdr agent start <agent-name> --kind kimi --pane <pane-id> -- --yolo`

## Verified pitfalls

- `Trust this folder?` on first launch -> folder trust is unset -> select `Trust this folder` before the mission -> Kimi says it remembers that folder, so later launches do not ask.
