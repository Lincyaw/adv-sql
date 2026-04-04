# Design: Slow Query Adversarial Benchmark

**Status**: DRAFT
**Created**: 2026-04-03
**Last Updated**: 2026-04-03

## Overview
Define an adversarial benchmark framework for slow-query diagnosis and repair, built around finite root-cause atoms, controlled scenario construction, and judge-verified causal ground truth.

## Motivation
Slow queries are difficult to diagnose because the visible symptom is often a mixture of root causes, triggers, and secondary amplifiers. The core hypothesis behind this benchmark is that the set of root-cause atoms is bounded at the right abstraction layer, even though real incidents arise from many combinations of those atoms under changing workload and execution context.

If that hypothesis holds, the repository can support a benchmark framework that:

- starts from realistic database workloads instead of synthetic SQL-only tasks
- constructs degraded slow-query scenarios by targeted mutation
- evaluates whether a diagnosis agent can identify the true root cause and propose an effective repair
- keeps the benchmark evolving through adversarial generation while freezing validated cases as stable evaluation samples

## Design Details

### Problem Framing

The benchmark is not a collection of isolated SQL strings. Its basic sample unit is a complete scenario:

- a baseline workload and database state
- a controlled mutation that exposes one or more target root-cause atoms
- observable evidence that a human operator could realistically inspect
- a judge-validated causal graph and repair evaluation

The benchmark focuses primarily on two tasks:

- root-cause identification
- repair proposal

Other structured outputs exist to support those two tasks rather than to replace them as the main objective.

### Core Hypothesis

The framework assumes:

- most diagnosable slow queries can be mapped to a finite set of root-cause atoms and their combinations
- visible execution symptoms such as full scans or spills are manifestations rather than root causes
- controlled composition of atoms, triggers, and secondary factors can generate a wide range of realistic slow-query cases

This hypothesis is intentionally limited to diagnosable cases. It does not claim that every possible slow-query incident can be cleanly reduced to a small ontology.

### Causal Layers

The framework separates slow-query reasoning into distinct layers:

- `root cause`: structural or primary reasons the query becomes slow
- `co-primary root cause`: multiple factors that jointly form the minimal sufficient cause set
- `secondary factor`: a non-primary factor that materially amplifies the degradation
- `trigger`: a condition that activates or reveals the degradation at a particular time or workload state
- `manifestation`: an observable execution anomaly pattern such as broad scans, spills, bad join order, or lock waits

These layers must not be collapsed into a single label set. In particular:

- manifestations such as full table scans are not root causes
- triggers explain why a latent issue becomes active now
- secondary factors explain why the impact becomes worse than the structural root cause alone would suggest

### Case Lifecycle

Each benchmark case has two forms:

- a frozen scenario snapshot used for stable evaluation
- provenance metadata describing how the case was generated and validated

The snapshot must be reproducible and stable. The provenance exists to support maintenance, extension, debugging, and re-validation. The framework may use a case generator internally, but validated benchmark cases must remain frozen evaluation artifacts.

### Agent Roles

The system contains three conceptual roles:

1. `Constructor / Generator`
   Selects target root-cause atoms and constructs a degraded scenario from a realistic baseline by controlled mutation.

2. `Diagnoser`
   Receives only realistic operator-visible evidence and produces a final structured diagnosis and repair proposal.

3. `Judge / Oracle`
   Uses constrained causal validation to determine whether the generated case is valid, whether the target atom was actually realized, and whether the diagnosis and repair are correct.

The judge is not a free-form language evaluator. It is an agent constrained by explicit validation logic and rules.

### Generator Strategy

The generator must operate by targeted construction rather than blind search.

Required properties:

- choose one or more target root-cause atoms first
- mutate a realistic baseline workload rather than inventing arbitrary SQL in isolation
- prefer semantic-preserving mutations over changes that alter the business task
- learn from prior slow-query examples and from diagnosis failure patterns
- optimize for high-value cases rather than merely producing any slow query

The intended generation pattern is:

`baseline system + targeted mutation + trigger condition -> degraded slow-query scenario`

The mutation space may include:

- query-level mutation
- schema and index mutation
- data distribution mutation
- statistics mutation
- resource and configuration mutation
- engine behavior mutation
- workload and concurrency mutation

### Impact and Difficulty

Generator reward must not be defined only by whether the diagnoser fails. A case is valuable only if it is both operationally meaningful and benchmark-valid.

Case selection therefore depends on three layers:

1. `Impact`
   The query meaningfully affects users or system health. Frequency is useful but not sufficient on its own.

2. `Validity`
   The case has clear causal structure, is reproducible, and is not merely ambiguous or under-specified.

3. `Difficulty`
   The case exposes a real weakness in the diagnoser rather than relying on noise or label impurity.

Impact should consider:

- business criticality
- degree of latency regression
- SLA or timeout violation
- resource amplification
- spillover effects on other queries or transactions

Difficulty is important but must not outrank validity.

### Judge Strategy

The judge should be an `agent + rules` hybrid.

Its responsibilities are:

- aggregate the relevant evidence
- run counterfactual or intervention-style validation when feasible
- determine whether the target atom is realized
- classify factors into root cause, co-primary root cause, secondary factor, trigger, and manifestation
- evaluate whether the proposed repair is valid and effective

Judge decisions must be grounded in causal validation rather than symptom matching alone.

### Root-Cause Purity

A scenario is not valid simply because it becomes slow. The target root-cause atom must be shown to be causally responsible.

The key standard is counterfactual:

- if the target cause is removed or repaired, the slowdown should largely disappear
- if only non-target factors are changed, the same recovery should not occur

A case may be classified as:

- `invalid`: slowdown exists but the intended target atom is not causally established
- `mixed`: the target atom contributes but is not clearly dominant
- `pure`: the target atom is dominant or part of the minimal sufficient root-cause set

The main benchmark should prefer pure cases, with mixed cases used only intentionally as harder settings.

### Multi-Root-Cause Cases

Some slow queries have more than one primary cause. The framework therefore allows multiple co-primary root causes.

Co-primary causes are defined as a minimal sufficient cause set:

- removing all members of the set resolves the main slowdown
- removing only part of the set does not adequately resolve it

This distinguishes co-primary causes from:

- secondary factors, which amplify but do not define the minimal sufficient cause set
- triggers, which activate the problem in a particular context

### Fixed Causal Schema

All validated cases are normalized into a fixed schema for the final causal graph.

Required node roles:

- `root cause`
- `co-primary root cause`
- `secondary factor`
- `trigger`
- `manifestation`
- `repair`

The graph structure is fixed across the benchmark. The ontology of concrete root-cause labels remains extensible.

The benchmark does not need confidence scores. Instead, the judge should record validation status where needed, such as whether a relation is verified versus only supported by available evidence.

### Diagnoser Output Contract

The diagnoser may reason internally however it chooses. The benchmark does not evaluate hidden reasoning traces.

The evaluated output is the final structured result:

- identified root cause or co-primary root-cause set
- secondary factors
- triggers
- manifestations
- repair proposal

The final representation should be cast into the fixed causal graph schema for comparison against judge output.

### Evidence Boundary

The diagnoser should only receive information a human operator could plausibly obtain in the relevant setting.

The framework should model this through evidence tiers rather than vague human assumptions. Example tiers may include:

- basic schema and `EXPLAIN`
- runtime evidence such as `EXPLAIN ANALYZE` and execution metrics
- operational evidence such as waits, locks, statistics state, and key configuration

Baseline comparison is a separate setting. Some tasks may include baseline evidence while others may require diagnosis from the degraded scenario alone.

### Primary Evaluation Targets

The benchmark prioritizes:

1. root-cause identification
2. repair quality

Other graph elements are important but secondary.

Scoring should be layered:

- primary score for correct root-cause identification
- additional score for correctly identifying secondary factors, triggers, and manifestations
- structural score for correct causal relationships

Root-cause correctness should dominate the score. Partial graph accuracy without the correct root cause should receive only limited credit.

### Repair Semantics

A repair is valid if it:

- preserves query semantics under the benchmark's strict setting
- eliminates or materially resolves the slow-query condition
- does not achieve speed by weakening the intended result

The benchmark should use strict semantic equivalence as the default. Pragmatic but not strictly equivalent repairs may be considered later as separate settings, but they are not part of the primary benchmark definition.

The repair space may include:

- index changes
- SQL rewrites
- statistics updates
- configuration changes
- resource adjustments
- workload-related mitigations

Any repair family is acceptable if it preserves semantics and resolves the slow-query regression.

### Repair Evaluation

Repair evaluation should be gated:

1. `Hard requirements`
   The repair preserves semantics and resolves the slow query.

2. `Soft ranking`
   Among correct repairs, prefer those with lower cost, fewer side effects, and closer alignment to the true root cause.

The benchmark must consider:

- local cost such as write amplification or storage overhead
- global side effects such as harming other queries, contention, or memory pressure

Workload-level regression testing is valuable but should be treated as an optional advanced evaluation mode rather than a mandatory requirement for every case.

### Engine Scope

The framework should be designed with stable interfaces that can support multiple database kernels, but the first implementation phase should target one kernel at a time rather than attempting simultaneous full parity.

The design therefore separates:

- shared causal schema and shared root-cause families
- engine-specific leaf atoms, evidence adapters, mutation logic, and repair actions

Shared layers provide a common language. Engine-specific atoms provide diagnosis fidelity.

### Shared Root-Cause Families

A first-pass shared family layer may include:

- `Access Path / Index Mismatch`
- `Query Form Blocks Optimization`
- `Statistics / Cardinality Estimation Issue`
- `Data Distribution Pathology`
- `Plan Stability / Parameter Sensitivity`
- `Resource / Configuration Bottleneck`
- `Concurrency / Contention`
- `Physical Layout / Partition-Pruning Failure`

The first implementation phase should not attempt to fully realize all families. It should implement a smaller subset behind the same interface and expand later.

### Research Inputs

The root-cause ontology should be derived from three sources together:

- academic literature for abstraction and prior taxonomy structure
- official database documentation for mechanism fidelity
- real-world slow-query cases for operational relevance and failure mode realism

These sources serve different roles and should not be treated as interchangeable.

## Interface Definition

The framework should expose stable interfaces at the design level:

### Baseline Provider

Supplies:

- a realistic workload baseline
- database state and schema
- baseline performance profile

### Mutation / Injection Interface

Supports:

- targeted root-cause atom selection
- controlled mutation over baseline scenarios
- mutation provenance capture

### Evidence Interface

Defines:

- evidence tiers available to the diagnoser
- normalized evidence export for each engine

### Judging Interface

Defines:

- causal validation workflow
- fixed-schema causal graph output
- purity and validity classification

### Repair Evaluation Interface

Defines:

- semantic equivalence checking
- slow-query resolution checking
- side-effect and optional workload-regression evaluation

## Related Concepts

- `slow-query-adversarial-benchmark` is the benchmark contract that the autonomous loop must preserve.
- [Slow Query AutoResearch Loop](slow-query-autoresearch-loop.md) extends this benchmark with a repository-local generation, diagnosis, scoring, and feedback loop.

## Constraints and Decisions

| Decision | Rationale | Alternative |
|----------|-----------|-------------|
| Use complete scenarios rather than SQL-only samples | Slow queries are properties of execution context, not just text | Benchmark isolated query strings only |
| Separate root cause, trigger, secondary factor, and manifestation | Prevents symptom labels from replacing causal diagnosis | Flatten all factors into one label space |
| Use a generator, diagnoser, and judge triad | Failing diagnosis alone does not prove a benchmark-valid case | Use only two adversarial agents |
| Normalize outputs into a fixed causal schema | Keeps evaluation consistent across cases and engines | Use case-specific free-form labels |
| Prioritize root-cause identification and repair | These are the most useful outputs for operators | Treat full causal graph reconstruction as the primary task |
| Default to strict semantic equivalence for repair | Keeps repair truth conditions objective | Allow business-equivalent but non-identical results in the primary benchmark |
| Keep workload regression as an advanced mode | It is valuable but significantly heavier | Require full workload regression for every repair |
| Design for multi-engine expansion but start per engine | Preserves fidelity while keeping the first implementation tractable | Force full cross-engine parity from the start |

## Open Questions

- [ ] Which engine should be implemented first for the initial end-to-end benchmark slice.
- [ ] Which concrete engine-specific root-cause atoms should form the first minimal implementation set.
- [ ] Which evidence tiers should be mandatory in the first evaluation setting.
- [ ] How strict repair cost and side-effect scoring should be in the first benchmark version.
