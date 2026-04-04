# Design: Codex Migration

**Status**: APPROVED
**Created**: 2026-04-03
**Last Updated**: 2026-04-03

## Overview
Migrate the repository's Claude-centric workflow assets into a Codex-first, repository-local workflow system while preserving the useful project conventions and reference material.

## Motivation
The current repository stores workflow knowledge under `.claude/skills/`, `.claude/commands/`, and `.claude/agents/`. That structure is useful as source material, but it does not map cleanly to Codex's native operating model. The migration needs to keep the repository self-contained, keep existing Claude materials for reference, and establish a Codex-native set of entry points that work through repository-local skills, commands, scripts, and documentation.

## Design Details

### Goals

- Keep the repository as the primary home for workflow assets.
- Make Codex-native discovery possible through `.agents/skills/`.
- Provide stable human and script entry points for command-style workflows.
- Preserve the intent of the Claude assets without forcing a 1:1 platform emulation.
- Keep the existing `.claude/` tree as reference material during and after migration.

### Non-Goals

- Reproducing Claude slash commands as platform-native commands.
- Reproducing Claude agent orchestration as a platform-native agent runtime.
- Deleting or rewriting the existing `.claude/` sources.

### Target Structure

```text
.agents/
  skills/
    vault/
    continuous-learning/
    project-design/
    project-planning/
    project-tdd/
    project-implementation/
    project-review/
    project-status/
    project-index-maintenance/
    project-evaluation/
    project-checkpoint/
  project/
    roles.md
    workflow.md

.codex/
  commands/
    design.md
    plan.md
    tdd.md
    status.md
    index-check.md
    eval.md
    checkpoint.md
    learn.md

scripts/
  codex_status.py
  codex_index_check.py

docs/
  codex-migration/
    README.md
    claude-to-codex-mapping.md
```

### Migration Layers

#### Layer 1: Codex Skills

Repository-local skills under `.agents/skills/` become the primary Codex operating surface. They describe:

- when a workflow applies
- how Codex should execute it
- which repository files and scripts are the canonical references

Two existing Claude skills migrate directly:

- `vault`
- `continuous-learning`

The Claude command and agent material becomes a second set of Codex skills, because Codex skills are the best place to encode decision rules and workflow guidance:

- `project-design`
- `project-planning`
- `project-tdd`
- `project-implementation`
- `project-review`
- `project-status`
- `project-index-maintenance`
- `project-evaluation`
- `project-checkpoint`

#### Layer 2: Command References

Repository-local command references under `.codex/commands/` replace Claude slash command documentation. These files are not platform-native commands; they are stable instructions for users and agents describing:

- purpose
- inputs and outputs
- exact repository files involved
- optional script helpers

This keeps command-style workflows easy to find without pretending that Codex exposes Claude's slash-command runtime.

#### Layer 3: Scripted Helpers

The most mechanical workflows should be executable via repository-local scripts instead of being implemented manually each time. Initial migration should provide:

- `scripts/codex_status.py`
- `scripts/codex_index_check.py`

Other workflows can remain documentation-first until the need for automation is clear.

#### Layer 4: Role Documentation

Claude agent roles are migrated as documentation, not as platform primitives. The repository should define role expectations in `.agents/project/`:

- `roles.md` for role mapping
- `workflow.md` for phase ordering and handoff expectations

These files explain how Codex skills subsume the old Claude roles.

## Interface Definition

### Skill Interface

Each Codex skill follows a repository-local skill contract:

- `SKILL.md` with `name` and `description`
- description optimized for trigger conditions
- references to repository scripts and command docs where appropriate

### Command Interface

Each command reference exposes:

- trigger phrase or use case
- read targets
- write targets
- verification expectations

### Index Interface

The repository design index continues to live in `.claude/index.yaml` and remains the source of truth for design, plan, and task document relationships. Migration work must register:

- the `codex-migration` concept
- its design document
- its migration plan
- any migration task files created

## Related Concepts

- `codex-migration` is currently the root migration concept for the repository workflow system.

## Constraints and Decisions

| Decision | Rationale | Alternative |
|----------|-----------|-------------|
| Keep `.claude/` as source material | Avoids destructive migration and preserves historical context | Delete Claude assets after migration |
| Make `.agents/skills/` the primary Codex surface | Codex natively reasons well over skill guides | Put all logic into scripts only |
| Use `.codex/commands/` as command references | Gives users and agents a stable command-oriented entry point | Fold command docs into each skill |
| Migrate Claude agents into role docs plus skills | Codex does not require 1:1 agent emulation | Create fake agent wrappers with unclear semantics |
| Automate only status and index checking first | These are mechanical and easy to validate | Automate every workflow immediately |

## Open Questions

- [ ] Whether additional script helpers are needed for `eval`, `checkpoint`, or `learn`.
- [ ] Whether `.claude/commands/` should eventually be marked deprecated in-file.
