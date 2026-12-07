-- ============================================================================
-- Designing Data-Intensive Applications: University Guest Lecture Schema
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";
CREATE EXTENSION IF NOT EXISTS "pg_stat_statements";
CREATE EXTENSION IF NOT EXISTS "btree_gist";

-- Drop existing tables if restarting container
DROP TABLE IF EXISTS order_items CASCADE;
DROP TABLE IF EXISTS product_reviews CASCADE;
DROP TABLE IF EXISTS orders CASCADE;
DROP TABLE IF EXISTS orders_partitioned CASCADE;
DROP TABLE IF EXISTS products CASCADE;
DROP TABLE IF EXISTS customers CASCADE;
DROP TABLE IF EXISTS benchmark_runs CASCADE;

-- ----------------------------------------------------------------------------
-- 1. CUSTOMERS TABLE (250,000 rows)
-- ----------------------------------------------------------------------------
CREATE TABLE customers (
    id SERIAL PRIMARY KEY,
    uuid UUID NOT NULL DEFAULT gen_random_uuid(),
    email VARCHAR(255) NOT NULL,
    full_name VARCHAR(120) NOT NULL,
    tier VARCHAR(20) NOT NULL DEFAULT 'FREE', -- FREE, PRO, ENTERPRISE
    country VARCHAR(50) NOT NULL DEFAULT 'US',
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Note: Intentionally NOT creating an index on `email` here!
-- An index `idx_customers_email` will be toggled to demonstrate Seq Scan vs Index Scan.

-- ----------------------------------------------------------------------------
-- 2. PRODUCTS TABLE (25,000 rows)
-- ----------------------------------------------------------------------------
CREATE TABLE products (
    id SERIAL PRIMARY KEY,
    sku VARCHAR(64) NOT NULL UNIQUE,
    title VARCHAR(255) NOT NULL,
    category VARCHAR(64) NOT NULL,
    price_cents INT NOT NULL CHECK (price_cents > 0),
    stock_quantity INT NOT NULL DEFAULT 0,
    tags TEXT[] DEFAULT ARRAY[]::TEXT[],
    specs JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 3. ORDERS TABLE (1,000,000 rows - Unpartitioned)
-- ----------------------------------------------------------------------------
CREATE TABLE orders (
    id SERIAL PRIMARY KEY,
    tracking_number VARCHAR(64) NOT NULL,
    customer_id INT NOT NULL, -- Intentionally unindexed FK initially
    order_date DATE NOT NULL,
    status VARCHAR(24) NOT NULL, -- PENDING, PROCESSING, SHIPPED, DELIVERED, CANCELLED
    total_cents INT NOT NULL DEFAULT 0,
    payload JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 4. ORDER_ITEMS TABLE (2,000,000 rows)
-- ----------------------------------------------------------------------------
CREATE TABLE order_items (
    id SERIAL PRIMARY KEY,
    order_id INT NOT NULL,
    product_id INT NOT NULL,
    quantity INT NOT NULL DEFAULT 1,
    unit_price_cents INT NOT NULL DEFAULT 0
);

-- ----------------------------------------------------------------------------
-- 5. PRODUCT_REVIEWS TABLE (300,000 rows)
-- ----------------------------------------------------------------------------
CREATE TABLE product_reviews (
    id SERIAL PRIMARY KEY,
    product_id INT NOT NULL,
    customer_id INT NOT NULL,
    rating INT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    headline VARCHAR(255) NOT NULL,
    review_text TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 6. ORDERS_PARTITIONED (Declarative Range Partitioning by Year/Quarter)
-- ----------------------------------------------------------------------------
CREATE TABLE orders_partitioned (
    id BIGINT NOT NULL,
    tracking_number VARCHAR(64) NOT NULL,
    customer_id INT NOT NULL,
    order_date DATE NOT NULL,
    status VARCHAR(24) NOT NULL,
    total_cents INT NOT NULL DEFAULT 0,
    PRIMARY KEY (id, order_date)
) PARTITION BY RANGE (order_date);

CREATE TABLE orders_part_2024_q1 PARTITION OF orders_partitioned
    FOR VALUES FROM ('2024-01-01') TO ('2024-04-01');

CREATE TABLE orders_part_2024_q2 PARTITION OF orders_partitioned
    FOR VALUES FROM ('2024-04-01') TO ('2024-07-01');

CREATE TABLE orders_part_2024_q3 PARTITION OF orders_partitioned
    FOR VALUES FROM ('2024-07-01') TO ('2024-10-01');

CREATE TABLE orders_part_2024_q4 PARTITION OF orders_partitioned
    FOR VALUES FROM ('2024-10-01') TO ('2025-01-01');

CREATE TABLE orders_part_2025_q1 PARTITION OF orders_partitioned
    FOR VALUES FROM ('2025-01-01') TO ('2025-04-01');

CREATE TABLE orders_part_2025_q2 PARTITION OF orders_partitioned
    FOR VALUES FROM ('2025-04-01') TO ('2025-07-01');

CREATE TABLE orders_part_2025_q3 PARTITION OF orders_partitioned
    FOR VALUES FROM ('2025-07-01') TO ('2025-10-01');

CREATE TABLE orders_part_2025_q4 PARTITION OF orders_partitioned
    FOR VALUES FROM ('2025-10-01') TO ('2026-01-01');

CREATE TABLE orders_part_2026_q1 PARTITION OF orders_partitioned
    FOR VALUES FROM ('2026-01-01') TO ('2026-04-01');

CREATE TABLE orders_part_default PARTITION OF orders_partitioned DEFAULT;

-- ----------------------------------------------------------------------------
-- 7. BENCHMARK LOGS / AUDIT TABLE
-- ----------------------------------------------------------------------------
CREATE TABLE benchmark_runs (
    id SERIAL PRIMARY KEY,
    scenario_id VARCHAR(64) NOT NULL,
    query_variant VARCHAR(24) NOT NULL,
    execution_time_ms NUMERIC(10, 3) NOT NULL,
    row_count INT NOT NULL,
    planning_time_ms NUMERIC(10, 3),
    buffer_hit_blocks INT,
    buffer_read_blocks INT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);
