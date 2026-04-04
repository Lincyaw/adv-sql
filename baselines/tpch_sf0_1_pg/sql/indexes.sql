create index idx_customer_mktsegment_custkey
    on customer (c_mktsegment, c_custkey);

create index idx_orders_custkey_orderdate_orderkey
    on orders (o_custkey, o_orderdate, o_orderkey);

create index idx_lineitem_orderkey_shipdate
    on lineitem (l_orderkey, l_shipdate);

create index idx_lineitem_shipdate_discount_quantity
    on lineitem (l_shipdate, l_discount, l_quantity);
