# Atomic Root Causes

Generators in this repository must construct cases against an explicit atomic
root-cause label. Each generated case should target one primary atom unless the
session explicitly asks for a mixed case.

## Currently Supported Runnable Atoms

- `missing_suitable_composite_index`
  The query loses a necessary composite access path and becomes slower while
  preserving semantics.

- `non_sargable_predicate`
  The query is rewritten into a semantics-preserving but non-indexable predicate
  form, which blocks the intended access path.

- `stale_statistics`
  The planner works with outdated or missing statistics and chooses a poorer
  plan while the query text and healthy access paths stay unchanged.

- `data_skew_hotspot`
  The data distribution changes so a previously reasonable plan degrades for a
  hotspot or long-tail slice under the same query semantics.

## Generator Rules

- Pick one atom from this list for each pure case.
- Record the chosen atom verbatim in `proposal.json`.
- Prefer a single dominant root cause over mixed or ambiguous cases.
- If a mutation accidentally introduces another stronger factor, discard the case
  or rewrite it until the intended atom is dominant again.
