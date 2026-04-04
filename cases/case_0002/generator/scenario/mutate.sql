DROP INDEX IF EXISTS idx_orders_customer_created_at;
CREATE INDEX idx_orders_created_at_desc
    ON orders (created_at DESC);
ANALYZE orders;
