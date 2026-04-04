# Index Check Command

Purpose: verify that `./.claude/index.yaml` matches the repository's design, plan, and task files.

## Preferred Command

```bash
python3 scripts/codex_index_check.py
```

## Fallback Reads

- `./.claude/index.yaml`
- `./.claude/designs/`
- `./.claude/plans/`
- `./.claude/tasks/`

## Expected Outcome

- Missing registrations, broken references, and undefined concepts are surfaced clearly.
