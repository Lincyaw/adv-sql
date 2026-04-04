# Task: Migrate Skills

**Date**: 2026-04-03
**Status**: DONE
**Plan**: [plan](../plans/2026-04-03-codex-migration.md)
**Design**: [design](../designs/codex-migration.md)
**Assignee**: implementer

## Objective
Create Codex-native repository skills that replace the operational role of the Claude skill, command, and agent assets.

## Inputs
- `.claude/skills/`
- `.claude/commands/`
- `.claude/agents/`

## Outputs
- `.agents/skills/*/SKILL.md`

## Acceptance Conditions
- [x] Existing Claude skills are rewritten as Codex skills
- [x] Project workflow skills cover design, planning, TDD, implementation, review, status, index, evaluation, and checkpoints
- [x] Skill descriptions are trigger-oriented rather than workflow summaries

## Notes
- Skills are the primary Codex surface
