# Repository Workflow

The repository now uses a Codex-first workflow built from skills, command references, scripts, and `.claude/` documents.

## Phase Order

1. Design
2. Planning
3. TDD
4. Implementation
5. Review
6. Evaluation or checkpointing as needed

## Primary Entry Points

- Skills: `./.agents/skills/`
- Command references: `./.codex/commands/`
- Design and planning records: `./.claude/`
- Mechanical helpers: `./scripts/`

## Notes

- `.claude/` remains the repository source of truth for design, planning, and learned history.
- `.agents/skills/` is the primary Codex operating surface.
