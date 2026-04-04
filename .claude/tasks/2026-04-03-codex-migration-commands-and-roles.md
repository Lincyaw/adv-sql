# Task: Migrate Commands and Roles

**Date**: 2026-04-03
**Status**: DONE
**Plan**: [plan](../plans/2026-04-03-codex-migration.md)
**Design**: [design](../designs/codex-migration.md)
**Assignee**: implementer

## Objective
Create Codex-facing command references and role documentation that preserve the useful Claude workflows without platform emulation.

## Inputs
- `.claude/commands/`
- `.claude/agents/`

## Outputs
- `.codex/commands/*.md`
- `.agents/project/roles.md`
- `.agents/project/workflow.md`

## Acceptance Conditions
- [x] Command references exist for each migrated Claude command
- [x] Role documentation maps Claude agents to Codex-first workflows
- [x] Workflow ordering is documented clearly
