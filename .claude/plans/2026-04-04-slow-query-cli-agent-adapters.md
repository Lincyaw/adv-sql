# Plan: Slow Query CLI Agent Adapters

**Date**: 2026-04-04
**Status**: IN_PROGRESS

## Requirements Restatement
Replace the repository-local deterministic generator and diagnoser defaults with external CLI-backed agents using `claude -p` or `codex exec`, while preserving the current AutoResearch loop, scoring, and campaign memory contracts.

## Related Designs

- [Slow Query AutoResearch Loop](../designs/slow-query-autoresearch-loop.md)
- [Slow Query Adversarial Benchmark](../designs/slow-query-adversarial-benchmark.md)

## Implementation Phases

### Phase 1: CLI Agent Invocation

- add provider resolution for `claude`, `codex`, and `local`
- add JSON-returning wrappers around `claude -p` and `codex exec`
- corresponding task: [task](../tasks/2026-04-04-cli-agent-provider-and-prompts.md)

### Phase 2: Generator and Diagnoser Integration

- route candidate selection through a CLI agent by default
- route diagnosis through a CLI agent by default
- preserve local fallback and deterministic repair-file materialization
- corresponding task: [task](../tasks/2026-04-04-cli-agent-loop-integration.md)

## Risk Assessment

| Risk | Level | Mitigation |
|------|-------|-----------|
| External CLI emits non-JSON text | HIGH | Use strict JSON-only prompts and a narrow parser with clear failure fallback |
| CLI tool is installed but unauthenticated or unavailable | HIGH | Resolve provider dynamically and fall back to `local` |
| LLM diagnosis emits unusable repair SQL | MEDIUM | Keep repair-file selection deterministic and keyed to predicted mechanism |
| CLI-backed generator selects invalid templates | MEDIUM | Constrain the prompt to choose only from validated template ids |

## Dependencies

- local `claude` or `codex` CLI availability for the fast path
- existing deterministic local fallback for reliability
