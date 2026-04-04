# Design Command

Purpose: create or update a design document in `./.claude/designs/` and keep `./.claude/index.yaml` synchronized.

## Use

- Trigger when a new concept needs design work.
- Trigger when an existing concept changes enough to affect interfaces, constraints, or related concepts.

## Read

- `./CLAUDE.md`
- `./.claude/commands/design.md`
- `./.claude/index.yaml`
- relevant files in `./.claude/designs/`

## Write

- `./.claude/designs/<concept>.md`
- `./.claude/index.yaml`

## Expected Outcome

- Design doc reflects the latest approved concept state.
- The concept is registered in the design index with valid relationships.
