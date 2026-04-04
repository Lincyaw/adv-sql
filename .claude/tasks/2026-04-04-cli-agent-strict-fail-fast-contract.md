# Task: CLI Agent Strict Fail-Fast Contract

**Date**: 2026-04-04
**Related Plan**: [2026-04-04-slow-query-cli-agent-adapters](../plans/2026-04-04-slow-query-cli-agent-adapters.md)
**Related Design**: [slow-query-autoresearch-loop](../designs/slow-query-autoresearch-loop.md)

## Goal
Remove repository-local fallback behavior from the generator and diagnoser so AutoResearch requires a working CLI provider and fails fast when provider discovery, invocation, or response validation fails.
