# Plan: Slow Query AutoResearch Loop

**Date**: 2026-04-03
**Status**: IN_PROGRESS

## Requirements Restatement
Extend the repository from a file-mediated campaign scaffold into a runnable repository-local AutoResearch loop that can generate slow-query cases, run them, diagnose them, verify and judge them, score their value, and feed the scored results back into the next generation step. The campaign objective must make two trends visible: diagnosis accuracy should trend downward while user impact trends upward.

## Related Designs

- [Slow Query Adversarial Benchmark](../designs/slow-query-adversarial-benchmark.md)
- [Slow Query AutoResearch Loop](../designs/slow-query-autoresearch-loop.md)

## Implementation Phases

### Phase 1: Memory and Value Contracts

- Add campaign-memory support for scored cases and autonomous-run summaries.
- Define reusable helper functions for diagnosis accuracy scoring, user impact scoring, and combined value scoring.
- Corresponding task: [task](../tasks/2026-04-03-autoresearch-loop-memory-and-value.md)

### Phase 2: Local Generator and Diagnoser

- Add a repository-local template catalog.
- Implement automatic candidate generation into `workspace/current_candidate/`.
- Implement automatic diagnosis from public evidence only.
- Corresponding task: [task](../tasks/2026-04-03-autoresearch-loop-local-agents.md)

### Phase 3: Autonomous Campaign Runner

- Add a top-level command that performs multiple end-to-end iterations.
- Persist per-iteration reports and auto-decisions.
- Update README and CLI help coverage.
- Corresponding task: [task](../tasks/2026-04-03-autoresearch-loop-runner-and-reporting.md)

## Risk Assessment

| Risk | Level | Mitigation |
|------|-------|-----------|
| Automatic generation produces inconsistent staged case metadata | HIGH | Normalize staged `case.json` identifiers and add tests around staging |
| Local diagnoser becomes too perfect or too weak, making the trend meaningless | HIGH | Use bounded heuristics with template priors and explicit score mapping |
| Value function overfits latency ratio and ignores user-visible severity | MEDIUM | Combine relative slowdown, absolute degraded latency, and query-family weight |
| Autonomous loop breaks existing run/verify commands | MEDIUM | Keep new behavior behind additive commands and preserve existing contracts |
| Campaign memory becomes fragmented across files | LOW | Centralize new scored records and run summaries under `memory/` |

## Dependencies

- Existing `run`, `verify`, `judge`, and campaign workspace contracts
- Existing validated case templates under `cases/`
- Local PostgreSQL environment when exercising end-to-end execution
