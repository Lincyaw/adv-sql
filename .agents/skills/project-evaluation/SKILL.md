---
name: project-evaluation
description: Use when defining or checking acceptance criteria, release readiness, or completion evidence for a repository change or feature.
---

# Project Evaluation

This skill replaces the operational role of Claude's `/eval` command.

## Use This Skill For

- Creating or updating acceptance criteria documents.
- Checking whether a change is ready to ship.
- Summarizing verification status.

## Required References

- `./.claude/commands/eval.md`
- relevant design, plan, task, and test files

## Workflow

1. State the feature or change under evaluation.
2. Separate capability verification from regression verification.
3. Use actual test, lint, and type-check evidence when available.
4. If evidence is missing, say so explicitly.
