# Task: Add Scripts and Docs

**Date**: 2026-04-03
**Status**: DONE
**Plan**: [plan](../plans/2026-04-03-codex-migration.md)
**Design**: [design](../designs/codex-migration.md)
**Assignee**: implementer

## Objective
Add helper scripts for mechanical workflows and write migration documentation for humans and agents.

## Inputs
- `.claude/commands/status.md`
- `.claude/commands/index.md`
- Migration design and plan documents

## Outputs
- `scripts/codex_status.py`
- `scripts/codex_index_check.py`
- `docs/codex-migration/README.md`
- `docs/codex-migration/claude-to-codex-mapping.md`

## Acceptance Conditions
- [x] Scripts execute locally
- [x] Migration docs explain how to use the new structure
- [x] Mapping doc covers skills, commands, and agents
