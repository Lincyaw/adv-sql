# Task: Define Demo Contract

**Date**: 2026-04-03
**Status**: DONE
**Plan**: [plan](../plans/2026-04-03-slow-query-demo-v0.md)
**Design**: [design](../designs/slow-query-adversarial-benchmark.md)
**Assignee**: planner

## Objective
Define the minimal filesystem contract for `demo v0`, including case folders, role-visible areas, and required artifacts.

## Inputs
- [Slow Query Adversarial Benchmark](../designs/slow-query-adversarial-benchmark.md)
- Demo discussion about role-separated folders and case-local artifacts

## Outputs
- Documented top-level folders such as `knowledge/`, `baselines/`, and `cases/`
- Documented per-case folders for generator, public evidence, hidden truth, diagnoser, and verifier
- Required artifact list and minimum required fields for each file

## Acceptance Conditions
- [x] The contract can express one full case without introducing a general mutation DSL
- [x] Folder visibility rules are explicit for generator, diagnoser, and verifier
- [x] The number of required artifact formats stays small enough for a first demo

## Notes
- Completed with the repository-local `knowledge/`, `baselines/`, and `cases/` layout plus the `case_0001` artifact contract
