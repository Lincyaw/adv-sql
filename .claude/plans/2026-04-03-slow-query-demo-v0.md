# Plan: Slow Query Demo V0

**Date**: 2026-04-03
**Status**: DONE

## Requirements Restatement
Build a minimal end-to-end demo for the slow-query benchmark concept without implementing the full adversarial framework. The demo should prove that one agent can mutate a healthy PostgreSQL baseline into a slow-query case, a second agent can inspect only public evidence and propose a root cause plus repair, and a verifier can check whether the diagnosis is correct and whether the repair preserves semantics while improving performance.

The demo should stay intentionally simple:

- single engine: PostgreSQL
- single case pipeline at a time
- filesystem-mediated interaction between roles
- fixed `run` and `verify` command entry points
- case history recorded as artifact files rather than a complex mutation DSL

## Related Designs
- [Slow Query Adversarial Benchmark](../designs/slow-query-adversarial-benchmark.md)

## Implementation Phases

### Phase 1: Define the demo filesystem contract
- Define the case directory layout, role-visible folders, and required artifact formats
- Keep the contract small enough that agents can operate by editing files directly
- Corresponding task: [define demo contract](../tasks/2026-04-03-slow-query-demo-contract.md)
- Completed with repository-local `knowledge/`, `baselines/`, and `cases/` scaffolding plus a role-separated `case_0001` example

### Phase 2: Define the execution and verification command surfaces
- Specify the minimal behavior of `run` and `verify`
- Keep execution deterministic and verification focused on root-cause correctness plus repair correctness
- Corresponding task: [define run and verify surfaces](../tasks/2026-04-03-slow-query-demo-run-and-verify.md)
- Completed with `scripts/slow_query_demo_run.py` and `scripts/slow_query_demo_verify.py`

### Phase 3: Prepare the first baseline and case materialization path
- Define the first PostgreSQL baseline, target query identity, and how a generated scenario is materialized into evidence
- Limit the first path to a small, understandable slice rather than full generality
- Corresponding task: [define baseline and case materialization](../tasks/2026-04-03-slow-query-demo-baseline-and-materialization.md)
- Completed with `baselines/pg_demo_01/` and `cases/case_0001/`

### Phase 4: Define agent prompts and permissions
- Define the generator, diagnoser, and verifier prompts for the demo
- Clearly separate readable and writable folders for each role
- Corresponding task: [define agent prompts](../tasks/2026-04-03-slow-query-demo-agent-prompts.md)
- Completed with repository-local prompts under `knowledge/`

### Phase 5: Define the first end-to-end demo session
- Define the expected happy-path session from baseline reset through verification and case freeze
- Clarify the minimum outputs needed to declare the demo successful
- Corresponding task: [define end-to-end demo session](../tasks/2026-04-03-slow-query-demo-end-to-end.md)
- Completed by materializing and verifying `case_0001` against a Docker-backed PostgreSQL instance

## Risk Assessment
| Risk | Level | Mitigation |
|------|-------|-----------|
| The demo inherits too much complexity from the full benchmark design | HIGH | Keep the demo contract centered on two commands, a small case folder layout, and a single-engine baseline |
| Agent behavior becomes hard to reproduce or inspect | HIGH | Use filesystem artifacts and append-only event logs as the source of truth for each case |
| Verification scope expands into full benchmark judging too early | MEDIUM | Restrict `verify` to root-cause correctness, semantic equivalence, and performance recovery |
| PostgreSQL setup details dominate the design work | MEDIUM | Define only the minimal baseline and command assumptions needed for the first demo |
| Artifact formats become too loose for later automation | MEDIUM | Fix a small set of required files now and leave optional fields for later expansion |

## Dependencies
- [Slow Query Adversarial Benchmark](../designs/slow-query-adversarial-benchmark.md)
- Repository-local support for `.claude/` design, plan, and task indexing
- A first PostgreSQL baseline and one target query family for the demo
