# PostgreSQL index-ordering notes

Relevant documentation for this case:

- A multicolumn B-tree index is most effective when query conditions constrain the leading, leftmost columns.
- `ORDER BY` can be satisfied directly from a matching B-tree index, and `ORDER BY ... LIMIT` benefits especially because the first `n` rows can be retrieved without scanning the remainder.
- For this workload, the healthy index shape is `(customer_id, created_at DESC)`. Replacing it with an index on `created_at` alone preserves semantics but removes the customer filter from the efficient access path.

Source links:

- https://www.postgresql.org/docs/current/indexes-multicolumn.html
- https://www.postgresql.org/docs/current/indexes-ordering.html
