CREATE INDEX IF NOT EXISTS idx_lineitem_orderkey_shipdate
  ON public.lineitem (l_orderkey, l_shipdate);

ANALYZE public.lineitem;
