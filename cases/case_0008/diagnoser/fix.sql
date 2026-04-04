CREATE INDEX IF NOT EXISTS idx_orders_custkey_orderdate_orderkey_shippriority
  ON orders (o_custkey, o_orderdate, o_orderkey, o_shippriority);

CREATE INDEX IF NOT EXISTS idx_lineitem_orderkey_shipdate_covering
  ON lineitem (l_orderkey, l_shipdate) INCLUDE (l_extendedprice, l_discount);

ANALYZE orders;
ANALYZE lineitem;
