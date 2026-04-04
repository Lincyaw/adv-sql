# Task: Define Run And Verify Surfaces

**Date**: 2026-04-03
**Status**: DONE
**Plan**: [plan](../plans/2026-04-03-slow-query-demo-v0.md)
**Design**: [design](../designs/slow-query-adversarial-benchmark.md)
**Assignee**: planner

## Objective
Define the exact behavior of the two fixed command entry points: `run` and `verify`.

## Inputs
- Demo requirement to keep execution and verification code-centric
- The planned filesystem contract for `demo v0`

## Outputs
- `run` command responsibilities, input paths, execution order, and produced artifacts
- `verify` command responsibilities, required inputs, verification checks, and produced verdict artifact
- Minimal assumptions about PostgreSQL setup and result collection

## Acceptance Conditions
- [x] `run` is defined as the single materialization path from baseline plus scenario files to public and hidden artifacts
- [x] `verify` is defined as the single validation path for root-cause correctness and repair correctness
- [x] Verification scope is restricted to semantic equivalence and performance recovery for the first demo

## Notes
- Completed with `scripts/slow_query_demo_run.py` and `scripts/slow_query_demo_verify.py`
