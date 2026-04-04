# Design: Slow Query AutoResearch Loop

**Status**: DRAFT
**Created**: 2026-04-03
**Last Updated**: 2026-04-04

## Overview
Define a repository-local AutoResearch loop that can generate slow-query cases, run them, diagnose them, judge the diagnosis, score case value, and feed the results back into the next generation step.

## Motivation
The current repository proves that slow-query cases can be materialized, diagnosed, and verified, but it still relies on external manual handoffs between the research step, the diagnoser step, and the final campaign decision. That is sufficient for a scaffold, but it does not satisfy the stronger AutoResearch pattern where the system iterates end to end against an explicit objective.

The required objective for the first autonomous loop is:

- produce benchmark-valid slow-query cases
- prefer cases with higher user-visible impact
- prefer cases that lower diagnoser accuracy
- record those two trends explicitly so campaign progress is visible

The loop therefore needs two additional capabilities beyond the current demo:

- a repository-local generator that can propose the next candidate without manual file edits
- a value function that turns run and judgement outputs into a measurable reward signal

## Design Details

### Loop Phases

The first repository-local loop uses the following phases:

1. `Research refresh`
   Build campaign context from the program, baseline metadata, and recent memory.

2. `Candidate generation`
   Choose the next mutation template and write a promotable candidate into `workspace/current_candidate/`.

3. `Materialization and execution`
   Stage the candidate into a fresh case, restore the baseline, apply the mutation, and export public and hidden evidence.

4. `Diagnosis`
   Run a diagnoser agent over public evidence only and emit `diagnosis.json` plus an optional repair.

5. `Verification and judgement`
   Verify repair semantics and speed recovery, then judge diagnosis relevance against the hidden truth.

6. `Value scoring`
   Compute diagnosis-accuracy, user-impact, and combined value metrics for the case.

7. `Feedback`
   Append the scored result to campaign memory and use it in the next candidate-selection step.

The loop must be callable through one top-level command that can execute multiple iterations in sequence.

### Agent Boundary

The autonomous loop uses replaceable agent adapters:

- `generator adapter`
  Chooses a candidate from the validated template catalog and emits the same workspace artifacts that a research agent would write.
- `diagnoser adapter`
  Reads only `public/` evidence and emits the diagnosis contract expected by the verifier and judge.
- `value evaluator`
  Reads run, verify, and judge artifacts and emits scored campaign memory.

The loop should use external CLI agents such as `claude -p` or `codex exec` as a hard requirement. Missing or broken CLI providers must fail fast instead of falling back to a second execution path.

### Candidate Template Catalog

The generator must not invent arbitrary SQL from scratch in the first autonomous loop. Instead it operates over a catalog of validated mutation templates derived from repository cases.

Each template records:

- source case path
- baseline id
- target query id
- intended root-cause atom
- estimated difficulty prior
- estimated user-impact prior
- optional query-family weight

The generator copies proposal, scenario, workload, mutation, and reference content from the source case into `workspace/current_candidate/`, while normalizing case-local identifiers so the staged case remains internally consistent.

This keeps generation reproducible and benchmark-valid while still allowing the loop to select progressively more valuable cases.

### Selection Policy

The generator uses a two-stage policy:

1. `Calibration start`
   If the campaign has no scored history, choose the easiest low-impact template first to establish a baseline diagnoser score.

2. `Escalation`
   For later iterations, prefer templates whose estimated user-impact is at least as high as the last scored case and whose estimated diagnosis accuracy is at most as high as the last scored case.

If multiple candidates satisfy the escalation constraints, choose the one with the highest estimated value. If none satisfy them, choose the highest-value unseen candidate.

This policy is deliberately simple. Its purpose is not to be the smartest research planner, but to make the trend objective visible and repeatable:

- diagnosis accuracy should move downward over iterations
- user-impact should move upward over iterations

### Diagnosis Accuracy Metric

The value evaluator turns judge output into a normalized diagnosis-accuracy score:

- `family_match` -> `1.00`
- `mechanism_related` -> `0.50`
- `partial` -> `0.25`
- `missing` or `unrelated` -> `0.00`

This keeps the metric aligned with the existing judge semantics while exposing a scalar score for trend tracking and candidate valuation.

### User Impact Metric

The user-impact score must reflect both visible latency pain and business-facing severity.

The first implementation uses three components:

- `slowdown component`
  Derived from degraded latency divided by baseline latency.
- `absolute latency component`
  Derived from degraded execution time, with stronger credit once the slowdown reaches clearly noticeable latency bands.
- `query-family weight`
  A template prior that captures whether the query is closer to an interactive pain point or a lower-urgency analytical pain point.

The normalized score range is `0..100`.

This first implementation intentionally focuses on user-visible performance and does not attempt workload-wide blast-radius modeling.

### Combined Case Value

The combined value score is the metric that the generator should optimize for after each iteration.

The value function is:

`value_score = user_impact_score * (1 - diagnosis_accuracy_score)`

Interpretation:

- a case with low user impact is not very valuable even if diagnosis fails
- a case with high impact but perfect diagnosis is useful as calibration, but not adversarially valuable
- a case with both high impact and low diagnosis accuracy is maximally valuable

### Campaign Memory

Campaign memory is extended with scored case records. Each record stores:

- case id
- source template id
- intended atom
- diagnosis relevance label
- diagnosis accuracy score
- user impact score
- value score
- baseline and degraded latency
- speedup ratio after repair when available

The campaign loop also emits a summary report for each autonomous run containing:

- per-iteration metrics
- first and last diagnosis-accuracy scores
- first and last user-impact scores
- whether the trend moved in the desired direction

### Automatic Decision Policy

The first autonomous loop may auto-accept a case into campaign memory when:

- repair verification passes
- diagnosis judgement exists
- the case value score exceeds a configurable threshold

Otherwise it is auto-rejected, but its scored result still remains in memory so the generator can learn from it.

### Constraints

- The diagnoser must read only `public/` evidence.
- The generator must remain reproducible without external services.
- The first autonomous loop should prefer pure single-atom cases.
- The loop must preserve the current run/verify contracts so existing cases and tests remain usable.
- Campaign history must remain append-only.

## Interface Definition

The autonomous loop adds these interfaces:

### Generator Interface

- input: campaign program, baseline manifest, recent scored memory
- output: `workspace/current_candidate/candidate_mutations.json`
- output: `workspace/current_candidate/research_notes.md`

### Diagnoser Interface

- input: `cases/<case_id>/public/`
- output: `cases/<case_id>/diagnoser/diagnosis.json`
- optional output: `cases/<case_id>/diagnoser/fix.sql`
- optional output: `cases/<case_id>/diagnoser/fix_query.sql`

### Value Evaluator Interface

- input: `public/metrics.json`, `verifier/verdict.json`, `judge/judgement.json`, template metadata
- output: scored campaign-memory record

### CLI Interface

The loop runner should expose commands for:

- automatic candidate generation
- automatic diagnosis for a materialized case
- case-value scoring
- multi-iteration autonomous execution

## Related Concepts

- [Slow Query Adversarial Benchmark](slow-query-adversarial-benchmark.md) — Provides the benchmark contracts that the autonomous loop must preserve.

## Constraints and Decisions

| Decision | Rationale | Alternative |
|----------|-----------|-------------|
| Require CLI-backed generator and diagnoser adapters | Makes provider failures visible immediately and avoids hidden behavior drift between demo and production execution paths | Keep local deterministic adapters as a fallback |
| Generate from validated template cases first | Preserves benchmark validity and reproducibility | Synthesize arbitrary new SQL mutations from scratch |
| Track diagnosis accuracy as a scalar derived from judge relevance | Reuses existing judgement semantics while enabling trend analysis | Introduce a second incompatible scoring system |
| Define case value as impact times diagnosis gap | Makes the target objective explicit and aligned with the user request | Rank impact and difficulty independently without a combined reward |
| Require monotonic-style escalation when possible | Makes the campaign trend visible across iterations | Always choose the globally highest-value case immediately |

## Open Questions

- [ ] When external LLM-backed agents are introduced, which adapter should be replaced first.
- [ ] Whether mixed multi-atom cases should be part of the first autonomous loop or only a later hard mode.
- [ ] Whether workload-wide blast-radius metrics should become part of the user-impact score in a later version.
