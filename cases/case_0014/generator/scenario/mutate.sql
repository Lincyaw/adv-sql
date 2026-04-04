-- Drift lineitem far away from the analyzed distribution without refreshing stats.
INSERT INTO lineitem (
    l_orderkey,
    l_partkey,
    l_suppkey,
    l_linenumber,
    l_quantity,
    l_extendedprice,
    l_discount,
    l_tax,
    l_returnflag,
    l_linestatus,
    l_shipdate,
    l_commitdate,
    l_receiptdate,
    l_shipinstruct,
    l_shipmode,
    l_comment
)
SELECT
    900000000 + gs,
    910000000 + gs,
    920000000 + gs,
    1,
    1.00,
    100.00,
    0.08,
    0.00,
    'N',
    'O',
    DATE '1996-01-01' + ((gs - 1) % 365),
    DATE '1996-01-02' + ((gs - 1) % 365),
    DATE '1996-01-03' + ((gs - 1) % 365),
    'DELIVER IN PERSON',
    'AIR',
    'stale statistics row'
FROM generate_series(1, 300000) AS gs;
