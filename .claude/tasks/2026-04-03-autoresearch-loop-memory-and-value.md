# Task: AutoResearch Loop Memory And Value

**Date**: 2026-04-03
**Related Plan**: [2026-04-03-slow-query-autoresearch-loop](../plans/2026-04-03-slow-query-autoresearch-loop.md)
**Related Design**: [slow-query-autoresearch-loop](../designs/slow-query-autoresearch-loop.md)

## Goal
Add campaign-memory records and value-scoring helpers that expose diagnosis accuracy, user impact, and combined case value as stable repository-local artifacts.

## Scope

- extend `CampaignPaths` for scored memory outputs
- add helper logic for score normalization and reporting
- test the score mapping and persistence behavior
