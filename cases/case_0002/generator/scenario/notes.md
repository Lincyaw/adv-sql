Demo v0 case for `pg_demo_01`:

- target query: `q_orders_by_customer`
- root cause: `missing_suitable_composite_index`
- mutation: replace the customer-history composite index with a `created_at`-only index
- expected manifestation: the query still returns the same rows, but it can no longer use the leftmost customer filter to jump straight to the relevant range, so it scans much more of the index before `LIMIT 50` is satisfied
- intended repair: restore `idx_orders_customer_created_at`
