# Task: AutoResearch Loop Runner And Reporting

**Date**: 2026-04-03
**Related Plan**: [2026-04-03-slow-query-autoresearch-loop](../plans/2026-04-03-slow-query-autoresearch-loop.md)
**Related Design**: [slow-query-autoresearch-loop](../designs/slow-query-autoresearch-loop.md)

## Goal
Add a top-level autonomous runner that executes multiple full-loop iterations, records the case-value report, and surfaces the trend of falling diagnosis accuracy with rising user impact.

## Scope

- add multi-iteration CLI entry points
- persist autonomous-run summaries
- cover the new CLI paths in tests and docs
