CREATE INDEX IF NOT EXISTS idx_lineitem_q6_cover
  ON public.lineitem (l_shipdate, l_discount, l_quantity)
  INCLUDE (l_extendedprice)
  WHERE l_shipdate >= DATE '1996-01-01'
    AND l_shipdate < DATE '1997-01-01'
    AND l_discount >= 0.07
    AND l_discount <= 0.09
    AND l_quantity < 25;

ANALYZE public.lineitem;
