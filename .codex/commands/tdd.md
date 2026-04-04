# TDD Command

Purpose: drive repository changes through deliberate pytest-first development.

## Use

- Trigger when changing behavior and the change should be protected by tests.

## Read

- `./CLAUDE.md`
- `./.claude/commands/tdd.md`
- relevant plan and task files

## Verify

- `uv run pytest <target>`
- `uv run ruff check <changed-files>`
- `uv run mypy <changed-files>`
