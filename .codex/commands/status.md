# Status Command

Purpose: summarize workflow state across design docs, plans, tasks, index health, and git status.

## Preferred Command

```bash
python3 scripts/codex_status.py
```

## Fallback Reads

- `./.claude/index.yaml`
- `./.claude/designs/`
- `./.claude/plans/`
- `./.claude/tasks/`
- `git status --short`
