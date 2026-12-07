-- ============================================================================
-- Designing Data-Intensive Applications: High-Volume Seed Generator
-- Generates 1,000,000+ orders, 2M items, 250k customers, 25k products, 300k reviews
-- Fast execution via set-returning generate_series() in ~15-25 seconds.
-- ============================================================================

\timing on

-- Temporarily optimize for bulk data generation
SET maintenance_work_mem = '512MB';
SET synchronous_commit = OFF;

\echo 'Starting bulk data generation for DDIA Lecture Demo...'

-- 1. SEED CUSTOMERS (250,000 rows)
\echo 'Seeding 250,000 customers...'
INSERT INTO customers (id, email, full_name, tier, country, metadata, created_at)
SELECT
    s AS id,
    'user_' || s || '@' || (ARRAY['gmail.com', 'outlook.com', 'university.edu', 'fastmail.com', 'enterprise.io', 'mit.edu', 'stanford.edu'])[(s % 7) + 1] AS email,
    (ARRAY['Alex', 'Jordan', 'Taylor', 'Morgan', 'Sam', 'Chris', 'Pat', 'Jamie', 'Cameron', 'Riley'])[(s % 10) + 1] || ' ' ||
    (ARRAY['Smith', 'Johnson', 'Williams', 'Brown', 'Jones', 'Garcia', 'Miller', 'Davis', 'Rodriguez', 'Martinez'])[(s % 10) + 1] AS full_name,
    (ARRAY['FREE', 'PRO', 'ENTERPRISE'])[(s % 3) + 1] AS tier,
    (ARRAY['US', 'UK', 'DE', 'FR', 'PK', 'CA', 'JP', 'IN', 'AU', 'BR'])[(s % 10) + 1] AS country,
    jsonb_build_object(
        'loyalty_points', (s * 17) % 5000,
        'device', (ARRAY['ios', 'android', 'desktop', 'linux_workstation'])[(s % 4) + 1],
        'vip', (s % 25 = 0),
        'preferences', jsonb_build_object(
            'newsletter', (s % 2 = 0),
            'two_factor_auth', (s % 3 = 0)
        )
    ) AS metadata,
    NOW() - ((s % 1000) || ' days')::INTERVAL - ((s % 86400) || ' seconds')::INTERVAL AS created_at
FROM generate_series(1, 250000) AS s;

SELECT setval('customers_id_seq', 250000);

-- 2. SEED PRODUCTS (25,000 rows)
\echo 'Seeding 25,000 products...'
INSERT INTO products (id, sku, title, category, price_cents, stock_quantity, tags, specs, created_at)
SELECT
    s AS id,
    'SKU-' || lpad(s::text, 6, '0') AS sku,
    (ARRAY['Ultra', 'Pro', 'Smart', 'Elite', 'Eco', 'Quantum', 'Hyper', 'Flex', 'Air', 'Titanium'])[(s % 10) + 1] || ' ' ||
    (ARRAY['Headphones', 'Laptop Stand', 'Mechanical Keyboard', '4K Monitor', 'USB-C Dock', 'Webcam', 'Microphone', 'Mousepad', 'Ergonomic Chair', 'Desk Lamp'])[(s % 10) + 1] || ' Gen ' || ((s % 5) + 1) AS title,
    (ARRAY['Electronics', 'Office Supplies', 'Audio', 'Peripherals', 'Furniture', 'Accessories'])[(s % 6) + 1] AS category,
    ((s * 199) % 95000) + 1000 AS price_cents,
    (s * 7) % 500 AS stock_quantity,
    ARRAY['featured', 'tech', 'hardware', (ARRAY['new', 'refurbished', 'clearance'])[(s % 3) + 1]] AS tags,
    jsonb_build_object(
        'wireless', (s % 2 = 0),
        'bluetooth', (s % 3 = 0),
        'power_draw_watts', 5 + (s % 120),
        'weight_grams', 100 + (s % 800),
        'rating_avg', round((3.0 + ((s % 20) / 10.0))::numeric, 2),
        'architecture', (ARRAY['ARM64', 'x86_64', 'RISC-V', 'Embedded'])[(s % 4) + 1]
    ) AS specs,
    NOW() - ((s % 700) || ' days')::INTERVAL AS created_at
FROM generate_series(1, 25000) AS s;

SELECT setval('products_id_seq', 25000);

-- 3. SEED ORDERS (1,000,000 rows)
\echo 'Seeding 1,000,000 orders...'
INSERT INTO orders (id, tracking_number, customer_id, order_date, status, total_cents, payload, created_at)
SELECT
    s AS id,
    'TRK-' || lpad(s::text, 8, '0') || '-' || substr(md5(s::text), 1, 6) AS tracking_number,
    ((s * 37) % 250000) + 1 AS customer_id,
    (DATE '2024-01-01' + ((s % 750) || ' days')::INTERVAL)::DATE AS order_date,
    (ARRAY['PENDING', 'PROCESSING', 'SHIPPED', 'DELIVERED', 'CANCELLED'])[(s % 5) + 1] AS status,
    ((s * 53) % 250000) + 1500 AS total_cents,
    jsonb_build_object(
        'payment_method', (ARRAY['stripe', 'paypal', 'apple_pay', 'crypto', 'wire_transfer'])[(s % 5) + 1],
        'shipping_speed', (ARRAY['standard', 'express', 'priority_next_day'])[(s % 3) + 1],
        'discount_applied_cents', (s % 2500),
        'is_gift', (s % 9 = 0),
        'fraud_risk_score', round(((s % 1000) / 1000.0)::numeric, 3)
    ) AS payload,
    (TIMESTAMPTZ '2024-01-01 00:00:00+00' + ((s % 750) * 86400 + (s % 86400) || ' seconds')::INTERVAL) AS created_at
FROM generate_series(1, 1000000) AS s;

SELECT setval('orders_id_seq', 1000000);

-- 4. SEED ORDER_ITEMS (2,000,000 rows)
\echo 'Seeding 2,000,000 order items...'
INSERT INTO order_items (id, order_id, product_id, quantity, unit_price_cents)
SELECT
    s AS id,
    ((s - 1) / 2) + 1 AS order_id,
    ((s * 13) % 25000) + 1 AS product_id,
    (s % 4) + 1 AS quantity,
    ((s * 31) % 15000) + 999 AS unit_price_cents
FROM generate_series(1, 2000000) AS s;

SELECT setval('order_items_id_seq', 2000000);

-- 5. SEED PRODUCT_REVIEWS (300,000 rows)
\echo 'Seeding 300,000 product reviews...'
INSERT INTO product_reviews (id, product_id, customer_id, rating, headline, review_text, created_at)
SELECT
    s AS id,
    ((s * 7) % 25000) + 1 AS product_id,
    ((s * 11) % 250000) + 1 AS customer_id,
    ((s * 3) % 5) + 1 AS rating,
    (ARRAY[
        'Amazing build quality and performance',
        'Decent for the price point, but room for improvement',
        'Could be much better under heavy data workloads',
        'Exceeded my expectations in our benchmark tests',
        'Disappointed with thermal throttling and battery',
        'Must buy for database engineers and architects',
        'Average throughput and latency profile',
        'Solid, highly reliable product overall'
    ])[(s % 8) + 1] AS headline,
    (ARRAY[
        'This hardware component has exceptional build quality, ultra low latency, and high durability for intensive daily database benchmarking.',
        'Battery life was slightly below advertised specs, but the wireless connectivity and display quality are stellar for system administration.',
        'Using this in our university computer lab. Perfect ergonomics, fast response times, and premium finish under concurrent stress tests.',
        'Great value for money. Easily connects via bluetooth and USB-C without requiring specialized kernel drivers or complex setup.',
        'Not impressed with customer service response, but the hardware itself works reasonably well for basic transactional queries.',
        'Designed with precision. Highly recommended for data engineers and software architects handling high-concurrency OLTP applications.',
        'Reliable, durable, and performs consistently under heavy multi-tenant workloads with zero packet drops.',
        'Average product. Expected higher bus bandwidth and better noise cancellation given the retail enterprise price point.'
    ])[(s % 8) + 1] || ' Verification token: ' || md5(s::text) AS review_text,
    NOW() - ((s % 500) || ' days')::INTERVAL AS created_at
FROM generate_series(1, 300000) AS s;

SELECT setval('product_reviews_id_seq', 300000);

-- 6. SEED PARTITIONED ORDERS (500,000 rows)
\echo 'Populating partitioned orders table (500,000 rows)...'
INSERT INTO orders_partitioned (id, tracking_number, customer_id, order_date, status, total_cents)
SELECT id, tracking_number, customer_id, order_date, status, total_cents
FROM orders
WHERE id <= 500000;

-- 7. VACUUM AND ANALYZE TO PRIME QUERY PLANNER STATISTICS
\echo 'Running VACUUM ANALYZE to compute table statistics for PostgreSQL Cost Planner...'
VACUUM ANALYZE customers;
VACUUM ANALYZE products;
VACUUM ANALYZE orders;
VACUUM ANALYZE order_items;
VACUUM ANALYZE product_reviews;
VACUUM ANALYZE orders_partitioned;

\echo 'Data seeding complete! Database is primed for high-performance lecturing.'
