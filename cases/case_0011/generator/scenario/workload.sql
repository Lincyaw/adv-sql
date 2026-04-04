select
    sum(l_extendedprice * l_discount) as revenue
from
    lineitem
where
    l_shipdate::timestamp >= timestamp '1996-01-01 00:00:00'
    and l_shipdate::timestamp < timestamp '1997-01-01 00:00:00'
    and l_discount between 0.08 - 0.01 and 0.08 + 0.01
    and l_quantity < 25;
