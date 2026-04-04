# Task: Define Baseline And Case Materialization

**Date**: 2026-04-03
**Status**: DONE
**Plan**: [plan](../plans/2026-04-03-slow-query-demo-v0.md)
**Design**: [design](../designs/slow-query-adversarial-benchmark.md)
**Assignee**: planner

## Objective
Define the first PostgreSQL baseline and the minimal path from a generated scenario folder to a materialized slow-query case.

## Inputs
- Demo requirement to use a single-engine, single-baseline starting point
- The decision to let generator artifacts drive case materialization through files

## Outputs
- First baseline definition and its required assets
- Target query identity and minimal workload assumptions
- Ordered materialization sequence from baseline reset through scenario application to evidence generation

## Acceptance Conditions
- [x] The first baseline is small enough to understand but rich enough to support at least one slow-query case
- [x] Materialization does not require a general planner or mutation DSL
- [x] The target query and generated evidence can support diagnosis plus repair verification

## Notes
- Completed with `baselines/pg_demo_01/` and the index-drop sample case under `cases/case_0001/`
