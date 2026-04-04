# Notes

This case is a pure `non_sargable_predicate` rewrite of TPC-H Q6.

The baseline workload is the standard discounted-revenue query over `lineitem`.
The healthy baseline index includes `l_shipdate` as the leading column, which
supports the original date range predicate. By casting `l_shipdate` to
`timestamp` in the `WHERE` clause, the query now filters on an expression of the
column instead of the raw indexed column, so PostgreSQL would need an
expression index to recover the same access path.

The rewrite keeps the query semantics intact because `l_shipdate` is a `date`
column and the comparison boundaries are aligned to midnight timestamps.

Sources:
- TPC-H v2.18.0 standard specification, Query 6 functional definition: https://www.tpc.org/tpc_documents_current_versions/pdf/tpc-h_v2.18.0.pdf
- PostgreSQL documentation, "Indexes on Expressions": https://www.postgresql.org/docs/15/indexes-expressional.html
