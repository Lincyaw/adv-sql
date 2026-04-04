DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS customers;

CREATE TABLE customers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE orders (
    id BIGSERIAL PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(id),
    created_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL,
    total_cents INTEGER NOT NULL
);

INSERT INTO customers (id, name)
SELECT
    customer_id,
    'customer-' || customer_id::TEXT
FROM generate_series(1, 1000) AS customer_id;

INSERT INTO orders (customer_id, created_at, status, total_cents)
SELECT
    ((row_id - 1) % 1000) + 1,
    NOW() - make_interval(days => (row_id % 365), secs => row_id % 86400),
    CASE
        WHEN row_id % 10 = 0 THEN 'refunded'
        WHEN row_id % 3 = 0 THEN 'processing'
        ELSE 'completed'
    END,
    500 + ((row_id * 37) % 50000)
FROM generate_series(1, 50000) AS row_id;

CREATE INDEX idx_orders_customer_created_at
    ON orders (customer_id, created_at DESC);

ANALYZE customers;
ANALYZE orders;
