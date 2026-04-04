# Repository Workflow Roles

This repository no longer treats workflow roles as platform-native agents. Instead, Codex uses repository-local skills and command references to cover the same responsibilities.

## Role Mapping

| Claude Role | Codex-First Replacement |
|-------------|-------------------------|
| `architect` | `project-design` + `design` command reference |
| `planner` | `project-planning` + `plan` command reference |
| `tdd` | `project-tdd` + `tdd` command reference |
| `implementer` | `project-implementation` |
| `reviewer` | `project-review` + `eval` and `index-check` command references |

## Operating Model

- Skills decide when a workflow applies.
- Command references provide stable repository-local entry points.
- Scripts automate the most mechanical checks.
- The original files under `./.claude/agents/` remain reference material.
