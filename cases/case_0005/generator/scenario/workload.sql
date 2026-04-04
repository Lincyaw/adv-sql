SELECT
    id,
    customer_id,
    created_at,
    status,
    total_cents
FROM orders
WHERE customer_id::text = '42'
ORDER BY created_at DESC
LIMIT 50;
