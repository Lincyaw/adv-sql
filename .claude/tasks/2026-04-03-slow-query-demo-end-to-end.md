# Task: Define End-To-End Demo Session

**Date**: 2026-04-03
**Status**: DONE
**Plan**: [plan](../plans/2026-04-03-slow-query-demo-v0.md)
**Design**: [design](../designs/slow-query-adversarial-benchmark.md)
**Assignee**: planner

## Objective
Define the first end-to-end session flow for `demo v0`, from baseline reset to final verifier verdict.

## Inputs
- The demo filesystem contract
- The `run` and `verify` command definitions
- The first baseline and agent prompts

## Outputs
- Ordered session flow for one generated case
- Required artifacts at each stage of the pipeline
- Success criteria for declaring the demo operational

## Acceptance Conditions
- [x] The session flow is understandable without introducing additional orchestration layers
- [x] The pipeline has a clear handoff from generator to run, diagnoser, and verifier
- [x] The final success condition matches the demo goal: correct root cause and valid effective repair

## Notes
- Completed by running `case_0001` against a Docker-backed PostgreSQL instance and recording a passing verifier result
