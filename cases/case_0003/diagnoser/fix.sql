create index if not exists idx_lineitem_shipdate_discount_quantity
    on lineitem (l_shipdate, l_discount, l_quantity);

analyze lineitem;
