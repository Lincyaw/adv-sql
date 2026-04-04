# Research Notes: non_sargable_predicate

Relevant PostgreSQL documentation:

- Indexable clauses are generally of the form `indexed-column indexable-operator comparison-value`.
  Source: PostgreSQL 15 docs, Indexes Introduction.
  https://www.postgresql.org/docs/15/indexes-intro.html

- PostgreSQL can index expressions, but that requires an index defined on the same expression.
  A plain index on `customer_id` will not help a predicate like `customer_id::text = '42'`
  unless a matching expression index exists.
  Source: PostgreSQL 17 docs, Indexes on Expressions.
  https://www.postgresql.org/docs/17/indexes-expressional.html

Case-specific inference:

- The baseline workload filters by a single integer customer id and orders by `created_at DESC`
  with a composite index on `(customer_id, created_at DESC)`.
- Rewriting the predicate as `customer_id::text = '42'` preserves the intended row set for this
  workload but removes the simple btree access path on `customer_id`.
- This keeps the root cause pure: the slowdown comes from the predicate shape, not from missing
  statistics, data skew, or schema changes.
