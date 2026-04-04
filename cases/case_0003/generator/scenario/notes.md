# Notes

This case is based on the authoritative TPC-H benchmark baseline at scale
factor 0.1.

The target query is TPC-H Q6. The baseline provides a healthy composite index on
`lineitem (l_shipdate, l_discount, l_quantity)` to keep the query selective and
stable. The scenario drops that index, preserving query semantics while
degrading the access path.
