# Plan: Codex Migration

**Date**: 2026-04-03
**Status**: DONE

## Requirements Restatement
Rebuild the repository's Claude workflow assets as a Codex-first system. The repository should keep Claude materials as reference, but daily operation should be driven by repository-local Codex skills, command references, role documentation, and a small set of helper scripts.

## Related Designs
- [Codex Migration](../designs/codex-migration.md)

## Implementation Phases

### Phase 1: Create Codex migration scaffolding
- Create repository-local directories for skills, command references, role docs, scripts, and migration docs
- Corresponding task: [scaffold migration assets](../tasks/2026-04-03-codex-migration-scaffold.md)

### Phase 2: Migrate skills
- Convert Claude `vault` and `continuous-learning` into Codex-native skill documents
- Create project workflow skills derived from Claude commands and agent responsibilities
- Corresponding task: [migrate skills](../tasks/2026-04-03-codex-migration-skills.md)

### Phase 3: Migrate command references and role docs
- Create `.codex/commands/` documentation
- Create `.agents/project/` role and workflow mapping docs
- Corresponding task: [migrate commands and roles](../tasks/2026-04-03-codex-migration-commands-and-roles.md)

### Phase 4: Add helper scripts and migration docs
- Add mechanical helpers for status and index checks
- Write migration usage documentation and mapping tables
- Corresponding task: [add scripts and docs](../tasks/2026-04-03-codex-migration-scripts-and-docs.md)

### Phase 5: Register and verify
- Update `.claude/index.yaml`
- Verify repository structure and changed files
- Corresponding task: [verify migration](../tasks/2026-04-03-codex-migration-verify.md)

## Risk Assessment
| Risk | Level | Mitigation |
|------|-------|-----------|
| Migration becomes a literal copy instead of Codex-first | HIGH | Rewrite descriptions and workflows around Codex usage rather than Claude semantics |
| Scripts drift from documented behavior | MEDIUM | Keep command docs aligned with exact script names and expected outputs |
| Existing `.claude/` conventions become inconsistent | MEDIUM | Register all new design and plan files in `.claude/index.yaml` |
| Over-automation adds maintenance burden | LOW | Automate only status and index-check workflows in the first pass |

## Dependencies
- Existing `.claude/skills/`, `.claude/commands/`, and `.claude/agents/` files as source material
- Repository-local directory creation for `.agents/`, `.codex/`, and `scripts/`
