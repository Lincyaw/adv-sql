# Task: AutoResearch Loop Local Agents

**Date**: 2026-04-03
**Related Plan**: [2026-04-03-slow-query-autoresearch-loop](../plans/2026-04-03-slow-query-autoresearch-loop.md)
**Related Design**: [slow-query-autoresearch-loop](../designs/slow-query-autoresearch-loop.md)

## Goal
Implement repository-local generator and diagnoser adapters that can drive the campaign loop without manual file edits or external model credentials.

## Scope

- define the template catalog over validated cases
- generate promotable workspace candidates automatically
- diagnose materialized cases from public evidence only
- keep outputs compatible with verify and judge
