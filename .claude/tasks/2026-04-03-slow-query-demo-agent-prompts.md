# Task: Define Agent Prompts

**Date**: 2026-04-03
**Status**: DONE
**Plan**: [plan](../plans/2026-04-03-slow-query-demo-v0.md)
**Design**: [design](../designs/slow-query-adversarial-benchmark.md)
**Assignee**: planner

## Objective
Define the role prompts, folder permissions, and artifact responsibilities for the generator, diagnoser, and verifier roles.

## Inputs
- Demo requirement to use role-separated case folders
- Need for generator and diagnoser to communicate only through filesystem artifacts

## Outputs
- Generator prompt and writable paths
- Diagnoser prompt and writable paths
- Verifier prompt and writable paths
- Minimum artifact contract expected from each role

## Acceptance Conditions
- [x] Generator can build a case without direct access to diagnoser or verifier outputs
- [x] Diagnoser can operate using only public evidence
- [x] Verifier has access to the hidden truth and can validate the proposed repair

## Notes
- Completed with prompt files under `knowledge/generator/`, `knowledge/diagnoser/`, and `knowledge/verifier/`
