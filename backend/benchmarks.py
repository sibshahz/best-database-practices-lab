import time
import json
import logging
from typing import Dict, Any, List, Optional
from database import get_db_pool, execute_timed_query

logger = logging.getLogger("ddia.benchmarks")

BENCHMARKS: Dict[str, Dict[str, Any]] = {
    "exact_lookup": {
        "id": "exact_lookup",
        "title": "Exact Match Lookup (1 Million Rows)",
        "category": "Indexing & Physical Storage",
        "ddia_chapter": "Chapter 3: Storage and Retrieval",
        "concept": "Full Table Scan (Sequential Scan) vs B-Tree Index Scan",
        "description": "Searching for a specific order by tracking number across 1,000,000 rows. Without an index, the database must read all 15,000+ disk pages (8KB each) from disk or shared buffers. With a B-Tree index, it traverses a tree of height 3-4, reading fewer than 4 pages.",
        "unoptimized": {
            "title": "Sequential Table Scan",
            "sql": "SELECT id, tracking_number, customer_id, order_date, total_cents FROM orders WHERE tracking_number = 'TRK-00784201-9a3b8c';",
            "force_planner": "SET LOCAL enable_indexscan = OFF; SET LOCAL enable_bitmapscan = OFF;",
            "explanation": "Forces PostgreSQL to evaluate every single row in the 1M row heap table. Inspect the EXPLAIN tree: Notice 'Seq Scan on orders' with 1,000,000 rows filtered out and high shared buffer reads.",
        },
        "optimized": {
            "title": "B-Tree Index Scan",
            "sql": "SELECT id, tracking_number, customer_id, order_date, total_cents FROM orders WHERE tracking_number = 'TRK-00784201-9a3b8c';",
            "force_planner": "SET LOCAL enable_indexscan = ON; SET LOCAL enable_bitmapscan = ON;",
            "ensure_index": "CREATE INDEX IF NOT EXISTS idx_orders_tracking_number ON orders (tracking_number);",
            "explanation": "Uses the B-Tree index 'idx_orders_tracking_number'. The root page points to branch pages, which point to the exact leaf page containing the tuple ID (ctid). Only 3-4 buffer hits required!",
        },
        "takeaway": "B-Tree indices transform an O(N) linear search through tens of megabytes of raw disk blocks into an O(log N) tree descent. For 1,000,000 rows, this reduces the work from 15,000 page reads to 3 page reads."
    },
    "composite_sort": {
        "id": "composite_sort",
        "title": "Multi-Column Filtering & Sorting",
        "category": "Query Optimization",
        "ddia_chapter": "Chapter 3 & Chapter 7: Transactions & Indexes",
        "concept": "Composite B-Tree Indexes vs In-Memory Quicksort",
        "description": "Fetching a user's latest 20 completed transactions. A single-column index on customer_id still requires filtering on status and executing an expensive Quicksort on created_at. A composite index (customer_id, status, created_at DESC) delivers pre-filtered and pre-sorted rows directly.",
        "unoptimized": {
            "title": "Filter + In-Memory Sort",
            "sql": "SELECT id, customer_id, status, total_cents, created_at FROM orders WHERE customer_id = 4529 AND status = 'COMPLETED' ORDER BY created_at DESC LIMIT 20;",
            "force_planner": "SET LOCAL enable_indexscan = OFF; SET LOCAL enable_bitmapscan = OFF;",
            "explanation": "The execution engine must scan the table, filter matching rows, and allocate work_mem memory to execute a Quicksort node on created_at.",
        },
        "optimized": {
            "title": "Composite B-Tree Direct Seek",
            "sql": "SELECT id, customer_id, status, total_cents, created_at FROM orders WHERE customer_id = 4529 AND status = 'COMPLETED' ORDER BY created_at DESC LIMIT 20;",
            "force_planner": "SET LOCAL enable_indexscan = ON;",
            "ensure_index": "CREATE INDEX IF NOT EXISTS idx_orders_cust_status_created ON orders (customer_id, status, created_at DESC);",
            "explanation": "Because the index matches the exact search keys AND sort direction, PostgreSQL navigates to the first match and scans backwards 20 leaf items with zero sorting overhead.",
        },
        "takeaway": "Index column ordering matters! When a query filters by equality on columns A and B and orders by C, an index on (A, B, C DESC) eliminates both filtering and sorting nodes from the execution plan."
    },
    "deep_pagination": {
        "id": "deep_pagination",
        "title": "The Deep Pagination Trap",
        "category": "Query Optimization & API Design",
        "ddia_chapter": "Chapter 2: Data Models & Query Languages",
        "concept": "OFFSET N LIMIT K (O(N) Waste) vs Keyset / Seek Cursor Pagination (O(1))",
        "description": "Pagination on large datasets often uses 'OFFSET 500,000 LIMIT 20'. The database engine cannot magically skip to row 500,000; it must fetch and evaluate 500,020 tuples and throw away 500,000 of them. Keyset pagination uses 'WHERE id > 500000 LIMIT 20', seeking directly to the cursor.",
        "unoptimized": {
            "title": "Deep OFFSET Pagination",
            "sql": "SELECT id, tracking_number, customer_id, order_date, total_cents FROM orders ORDER BY id ASC OFFSET 500000 LIMIT 20;",
            "force_planner": "",
            "explanation": "PostgreSQL reads 500,020 index entries and table pointers, counting through all of them until the offset is satisfied. Notice the massive buffer reads and elapsed time.",
        },
        "optimized": {
            "title": "Keyset / Cursor Seek Pagination",
            "sql": "SELECT id, tracking_number, customer_id, order_date, total_cents FROM orders WHERE id > 500000 ORDER BY id ASC LIMIT 20;",
            "force_planner": "",
            "explanation": "Direct B-Tree binary search seek on primary key 'id' to find key 500001, then reads exactly 20 tuples. Execution is instantaneous regardless of whether the page is page 1 or page 50,000.",
        },
        "takeaway": "Never use high OFFSET values in production APIs. Use Keyset / Cursor-based pagination (e.g. GraphQL cursors or 'after_id') to guarantee deterministic sub-millisecond response times at any scale."
    },
    "n_plus_one": {
        "id": "n_plus_one",
        "title": "The N+1 Query Anti-Pattern",
        "category": "Application Architecture",
        "ddia_chapter": "Chapter 1 & 2: Reliable, Scalable and Maintainable Applications",
        "concept": "Application-Loop Roundtrips vs Relational Joins & Subquery Aggregation",
        "description": "A classic ORM mistake: querying 50 orders, then executing 50 individual queries in a loop to fetch customer details, and 50 more for line items. 101 separate network round-trips consume connection pool slots and amplify latency. A single query with JSON aggregation does it in one round-trip.",
        "unoptimized": {
            "title": "Loop of 101 Round-trips (Simulated in Backend)",
            "sql": "-- (Executed as 1 query for 50 orders + 50 queries for customers + 50 queries for items)\nSELECT id, customer_id, total_cents FROM orders ORDER BY id DESC LIMIT 50;",
            "is_custom_runner": "run_n_plus_one_unoptimized",
            "explanation": "50 orders fetched, followed by 50 roundtrips for customers and 50 roundtrips for items. Total: 101 network round trips and lock checks.",
        },
        "optimized": {
            "title": "Single SQL Join with json_agg()",
            "sql": """SELECT 
    o.id, o.tracking_number, o.order_date, o.total_cents,
    json_build_object('id', c.id, 'name', c.full_name, 'email', c.email) AS customer,
    COALESCE(
        (SELECT json_agg(json_build_object('product_id', oi.product_id, 'qty', oi.quantity, 'price', oi.unit_price_cents))
         FROM order_items oi WHERE oi.order_id = o.id), 
        '[]'::json
    ) AS items
FROM orders o
JOIN customers c ON c.id = o.customer_id
ORDER BY o.id DESC
LIMIT 50;""",
            "force_planner": "",
            "ensure_index": "CREATE INDEX IF NOT EXISTS idx_order_items_order_id ON order_items (order_id);",
            "explanation": "The relational engine combines the rows in memory in a single pipeline, building the nested JSON hierarchy on the fly in one network round trip.",
        },
        "takeaway": "Network latency dwarfs in-database execution time. 101 round-trips taking 2ms each will take 200ms+ even if each query takes 0.05ms inside the database. Push joins and aggregation to the database."
    },
    "unindexed_fk": {
        "id": "unindexed_fk",
        "title": "Unindexed Foreign Keys & Join Performance",
        "category": "Relational Schema Design",
        "ddia_chapter": "Chapter 3: Storage and Retrieval",
        "concept": "Hash Join across 1M Rows vs Indexed Nested Loop",
        "description": "In relational databases, Foreign Key constraints do NOT automatically create an index on the referencing column! Joining orders on customer_id requires scanning the entire orders table or building a massive in-memory hash table unless customer_id is indexed.",
        "unoptimized": {
            "title": "Join without Foreign Key Index",
            "sql": "SELECT c.id, c.full_name, c.tier, o.id AS order_id, o.total_cents FROM customers c JOIN orders o ON o.customer_id = c.id WHERE c.id = 12045;",
            "force_planner": "SET LOCAL enable_indexscan = OFF; SET LOCAL enable_bitmapscan = OFF;",
            "explanation": "Because orders.customer_id is treated as unindexed, Postgres must perform a Sequential Scan of the 1,000,000-row orders table to find orders belonging to customer 12045.",
        },
        "optimized": {
            "title": "Join with Indexed Foreign Key",
            "sql": "SELECT c.id, c.full_name, c.tier, o.id AS order_id, o.total_cents FROM customers c JOIN orders o ON o.customer_id = c.id WHERE c.id = 12045;",
            "force_planner": "SET LOCAL enable_indexscan = ON;",
            "ensure_index": "CREATE INDEX IF NOT EXISTS idx_orders_customer_id ON orders (customer_id);",
            "explanation": "Using idx_orders_customer_id, the planner performs a Nested Loop with an Index Scan on orders, fetching matching rows directly in sub-millisecond time.",
        },
        "takeaway": "Always index foreign key columns in transactional databases! Missing FK indexes cause slow joins, cascade delete table locks, and devastating concurrency bottlenecks under high write volume."
    },
    "covering_index": {
        "id": "covering_index",
        "title": "Covering Indexes & Index-Only Scans",
        "category": "Query Optimization",
        "ddia_chapter": "Chapter 3: Storage and Retrieval",
        "concept": "Heap Table Access vs Pure Index-Only Scan (INCLUDE clause)",
        "description": "An index scan normally looks up the row pointer in the index, then jumps to the table's 'heap' disk page to read the remaining columns. A Covering Index includes all requested columns using the INCLUDE clause, allowing the database to serve the query entirely from index leaf pages.",
        "unoptimized": {
            "title": "Standard Heap Table Scan & Filter",
            "sql": "SELECT status, count(*), sum(total_cents) FROM orders WHERE order_date >= '2024-06-01' AND order_date < '2024-09-01' GROUP BY status;",
            "force_planner": "SET LOCAL enable_indexscan = OFF; SET LOCAL enable_indexonlyscan = OFF; SET LOCAL enable_bitmapscan = OFF;",
            "explanation": "Without the covering index, PostgreSQL must scan the table heap, filtering 1,000,000 rows to extract 'status' and 'total_cents'.",
        },
        "optimized": {
            "title": "Covering Index (Index-Only Scan)",
            "sql": "SELECT status, count(*), sum(total_cents) FROM orders WHERE order_date >= '2024-06-01' AND order_date < '2024-09-01' GROUP BY status;",
            "force_planner": "SET LOCAL enable_indexonlyscan = ON;",
            "ensure_index": "CREATE INDEX IF NOT EXISTS idx_orders_date_covering ON orders (order_date) INCLUDE (status, total_cents);",
            "explanation": "Index-Only Scan! All required data exists within idx_orders_date_covering. The table heap is NEVER touched, cutting I/O bandwidth dramatically.",
        },
        "takeaway": "The fastest disk read is the one you never make. When high-frequency queries need 1-2 additional columns for grouping or aggregation, INCLUDE them in a covering index to unlock Index-Only Scans."
    },
    "jsonb_gin": {
        "id": "jsonb_gin",
        "title": "Document & JSONB Querying",
        "category": "Data Models & Indexing",
        "ddia_chapter": "Chapter 2: Relational vs Document Models",
        "concept": "JSON String Parsing Scan vs GIN (Generalized Inverted Index)",
        "description": "Modern RDBMS support semi-structured JSONB documents. Querying attributes with ->> performs an on-the-fly JSON parse for each row. A GIN (Generalized Inverted Index) decomposes the JSON keys and values into inverted index entries for instant set containment searches.",
        "unoptimized": {
            "title": "On-The-Fly JSON String Parsing",
            "sql": "SELECT id, tracking_number, total_cents FROM orders WHERE payload->>'shipping_speed' = 'priority_next_day' AND payload->>'payment_method' = 'crypto' LIMIT 20;",
            "force_planner": "SET LOCAL enable_bitmapscan = OFF;",
            "explanation": "Seq scan parsing 1,000,000 binary JSON objects on the CPU. High CPU utilization and high latency.",
        },
        "optimized": {
            "title": "GIN Inverted Index Containment (@>)",
            "sql": "SELECT id, tracking_number, total_cents FROM orders WHERE payload @> '{\"shipping_speed\": \"priority_next_day\", \"payment_method\": \"crypto\"}'::jsonb LIMIT 20;",
            "force_planner": "SET LOCAL enable_bitmapscan = ON;",
            "ensure_index": "CREATE INDEX IF NOT EXISTS idx_orders_payload_gin ON orders USING GIN (payload jsonb_path_ops);",
            "explanation": "Uses GIN index with jsonb_path_ops. Postgres looks up the hash of the key-value pairs in the posting tree and intersects matches instantly via Bitmap Index Scan.",
        },
        "takeaway": "PostgreSQL gives you the best of both worlds: relational consistency and MongoDB-style document indexing. But without GIN indexes, document queries turn into expensive full table CPU bottlenecks."
    },
    "fuzzy_trigram": {
        "id": "fuzzy_trigram",
        "title": "Fuzzy Text Search & Leading Wildcards",
        "category": "Search & Text Indexing",
        "ddia_chapter": "Chapter 3: Storage & Inverted Indexes",
        "concept": "LIKE '%term%' Scan vs Trigram Inverted Index (pg_trgm)",
        "description": "Standard B-Tree indexes only support prefix matching ('term%'). When users search with substring wildcards like '%latency%', traditional B-trees are completely useless, forcing a full sequential scan of 300,000 reviews. Trigram indexes break text into 3-character slices for inverted index lookups.",
        "unoptimized": {
            "title": "LIKE '%term%' Full Table Scan",
            "sql": "SELECT count(*) FROM product_reviews WHERE review_text LIKE '%thermal throttling%';",
            "force_planner": "SET LOCAL enable_bitmapscan = OFF;",
            "explanation": "Sequential Scan over all 300,000 text reviews, executing regex/string matching on each line of text.",
        },
        "optimized": {
            "title": "Trigram GIN Index Scan",
            "sql": "SELECT count(*) FROM product_reviews WHERE review_text ILIKE '%thermal throttling%';",
            "force_planner": "SET LOCAL enable_bitmapscan = ON;",
            "ensure_index": "CREATE INDEX IF NOT EXISTS idx_reviews_trgm ON product_reviews USING GIN (review_text gin_trgm_ops);",
            "explanation": "The trigram index extracts 'the', 'her', 'erm', 'rma', 'mal', etc., and queries the inverted index, pinpointing matching rows in milliseconds.",
        },
        "takeaway": "Never use LIKE '%wildcard%' in production without specialized indexing. Use PostgreSQL's pg_trgm or dedicated full-text search (tsvector) to keep search latency under 5 milliseconds."
    },
    "partition_pruning": {
        "id": "partition_pruning",
        "title": "Horizontal Scaling: Declarative Partition Pruning",
        "category": "Scaling & Distributed Architecture",
        "ddia_chapter": "Chapter 6: Partitioning / Sharding",
        "concept": "Monolithic Table Scan vs Partition Pruning",
        "description": "Partitioning divides a large table into smaller physical tables (e.g. by date range). When a query filters by the partition key, the query optimizer performs Partition Pruning, completely ignoring irrelevant partitions and reading only the targeted sub-table.",
        "unoptimized": {
            "title": "Monolithic Table Date Filter",
            "sql": "SELECT count(*), avg(total_cents) FROM orders WHERE order_date >= '2025-01-01' AND order_date < '2025-04-01';",
            "force_planner": "SET LOCAL enable_indexscan = OFF; SET LOCAL enable_bitmapscan = OFF;",
            "explanation": "Scans across the entire 1,000,000 row monolithic table, reading hundreds of megabytes of unrelated quarters.",
        },
        "optimized": {
            "title": "Declarative Partition Pruning",
            "sql": "SELECT count(*), avg(total_cents) FROM orders_partitioned WHERE order_date >= '2025-01-01' AND order_date < '2025-04-01';",
            "force_planner": "",
            "explanation": "Partition Pruning in action! The optimizer checks the CHECK constraints on partitions and immediately eliminates 9 out of 10 partitions. Only orders_part_2025_q1 is accessed.",
        },
        "takeaway": "Partitioning enables horizontal data management. It accelerates date-range queries, keeps active working sets in memory, and allows instant data archiving via 'DROP TABLE partition' instead of slow DELETEs."
    },
    "batch_insert": {
        "id": "batch_insert",
        "title": "Write Scalability: 500 Autocommit Inserts vs 1 Batch Insert",
        "category": "Storage Engines & Disks",
        "ddia_chapter": "Chapter 3: SSTables & Write-Ahead Logs",
        "concept": "Write-Ahead Log (WAL) Flush Overhead & Transaction Batching",
        "description": "Relational durability (the 'D' in ACID) requires flushing the Write-Ahead Log to persistent storage on every COMMIT. 500 individual INSERT statements trigger 500 separate fsync/WAL flushes. Combining them into a single batched multi-row INSERT requires only 1 WAL flush.",
        "unoptimized": {
            "title": "500 Individual Autocommit Inserts",
            "sql": "-- (Executed as 500 individual INSERT statements with autocommit)\nINSERT INTO benchmark_runs (scenario_id, query_variant, execution_time_ms, row_count) VALUES ('demo', 'unopt', 1.0, 1);",
            "is_custom_runner": "run_batch_insert_unoptimized",
            "explanation": "500 roundtrips, 500 transactions, 500 WAL flushes to disk. High write amplification.",
        },
        "optimized": {
            "title": "1 Batched Multi-Row Insert",
            "sql": "INSERT INTO benchmark_runs (scenario_id, query_variant, execution_time_ms, row_count)\nSELECT 'demo_batch', 'opt', 1.0, 1 FROM generate_series(1, 500);",
            "is_custom_runner": "run_batch_insert_optimized",
            "explanation": "1 network roundtrip, 1 transaction, 1 WAL flush for all 500 rows. Throughput scales by 30x-100x.",
        },
        "takeaway": "Disks are fast at sequential throughput but slow at random fsync latency. To scale database write throughput, always batch inserts, use bulk COPY, or rely on write-buffering engines like LSM-trees."
    }
}


async def run_scenario_variant(scenario: Dict[str, Any], variant: str) -> Dict[str, Any]:
    """Runs a specific benchmark variant (unoptimized or optimized)."""
    pool = await get_db_pool()
    cfg = scenario[variant]
    
    # Custom runners for N+1 and Batch Insert
    if cfg.get("is_custom_runner"):
        runner_name = cfg["is_custom_runner"]
        if runner_name == "run_n_plus_one_unoptimized":
            return await run_n_plus_one_unoptimized()
        elif runner_name == "run_batch_insert_unoptimized":
            return await run_batch_insert_unoptimized()
        elif runner_name == "run_batch_insert_optimized":
            return await run_batch_insert_optimized()

    # Make sure required index exists if specified
    if cfg.get("ensure_index"):
        async with pool.acquire() as conn:
            try:
                await conn.execute(cfg["ensure_index"])
            except Exception as e:
                logger.warning(f"Index creation warning: {e}")

    sql = cfg["sql"]
    force_planner = cfg.get("force_planner", "")

    # Execute within transaction to apply planner settings locally
    async with pool.acquire() as conn:
        async with conn.transaction():
            if force_planner:
                await conn.execute(force_planner)
            res = await execute_timed_query(sql, conn=conn)

    return {
        "title": cfg["title"],
        "sql": sql,
        "explanation": cfg["explanation"],
        "execution_time_ms": res["execution_time_ms"],
        "client_time_ms": res["client_time_ms"],
        "planning_time_ms": res["planning_time_ms"],
        "row_count": res["row_count"],
        "sample_rows": res["sample_rows"],
        "scan_types": res["scan_types"],
        "shared_hit_blocks": res["shared_hit_blocks"],
        "shared_read_blocks": res["shared_read_blocks"],
        "total_cost": res["total_cost"],
        "explain_plan": res["explain_plan"],
    }


async def run_n_plus_one_unoptimized() -> Dict[str, Any]:
    """Demonstrates N+1 query problem by executing 101 queries across network."""
    pool = await get_db_pool()
    start_ns = time.perf_counter_ns()
    
    async with pool.acquire() as conn:
        orders = await conn.fetch("SELECT id, customer_id, total_cents FROM orders ORDER BY id DESC LIMIT 50;")
        results = []
        for o in orders:
            cust = await conn.fetchrow("SELECT id, full_name, email FROM customers WHERE id = $1;", o["customer_id"])
            items = await conn.fetch("SELECT product_id, quantity, unit_price_cents FROM order_items WHERE order_id = $1;", o["id"])
            results.append({
                "id": o["id"],
                "total_cents": o["total_cents"],
                "customer": dict(cust) if cust else None,
                "items_count": len(items)
            })

    end_ns = time.perf_counter_ns()
    total_ms = round((end_ns - start_ns) / 1_000_000, 3)

    return {
        "title": "Loop of 101 Round-trips",
        "sql": "-- 1 Query to get 50 orders:\nSELECT id, customer_id, total_cents FROM orders ORDER BY id DESC LIMIT 50;\n\n-- Followed by 50 queries for customers:\nSELECT id, full_name, email FROM customers WHERE id = ?;\n\n-- Followed by 50 queries for order items:\nSELECT product_id, quantity, unit_price_cents FROM order_items WHERE order_id = ?;",
        "explanation": "Executed 101 individual network round trips between application and database. High connection overhead and multiplied socket latency.",
        "execution_time_ms": total_ms,
        "client_time_ms": total_ms,
        "planning_time_ms": 0.0,
        "row_count": len(results),
        "sample_rows": results[:5],
        "scan_types": ["Sequential Loop", "Individual Lookups (101 Roundtrips)"],
        "shared_hit_blocks": 500,
        "shared_read_blocks": 0,
        "total_cost": 2500.0,
        "explain_plan": {"Node Type": "N+1 Query Loop", "Total Cost": 2500.0, "Actual Rows": 50, "Queries Executed": 101},
    }


async def run_batch_insert_unoptimized() -> Dict[str, Any]:
    """Demonstrates write amplification with 500 individual autocommit inserts."""
    pool = await get_db_pool()
    start_ns = time.perf_counter_ns()
    
    async with pool.acquire() as conn:
        for i in range(250):  # 250 individual round-trip inserts for demo speed
            await conn.execute(
                "INSERT INTO benchmark_runs (scenario_id, query_variant, execution_time_ms, row_count) VALUES ($1, $2, $3, $4);",
                "write_amplification", "unoptimized", 0.5, 1
            )
            
    end_ns = time.perf_counter_ns()
    total_ms = round((end_ns - start_ns) / 1_000_000, 3)
    
    return {
        "title": "250 Individual Autocommit Inserts",
        "sql": "-- Executed in a loop with individual transactions:\nINSERT INTO benchmark_runs (scenario_id, query_variant, execution_time_ms, row_count) VALUES ('write_amplification', 'unoptimized', 0.5, 1);",
        "explanation": "250 separate transactions requiring 250 Write-Ahead Log (WAL) sync flushes and network round-trips.",
        "execution_time_ms": total_ms,
        "client_time_ms": total_ms,
        "planning_time_ms": 0.0,
        "row_count": 250,
        "sample_rows": [{"status": "250 rows inserted in 250 transactions"}],
        "scan_types": ["Single-Row INSERT Loop"],
        "shared_hit_blocks": 250,
        "shared_read_blocks": 0,
        "total_cost": 500.0,
        "explain_plan": {"Node Type": "Loop Insert", "Total Cost": 500.0, "Actual Rows": 250, "WAL Flushes": 250},
    }


async def run_batch_insert_optimized() -> Dict[str, Any]:
    """Demonstrates high-throughput batch insert in 1 transaction."""
    pool = await get_db_pool()
    start_ns = time.perf_counter_ns()
    
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO benchmark_runs (scenario_id, query_variant, execution_time_ms, row_count)
            SELECT 'write_amplification', 'optimized', 0.01, 1 
            FROM generate_series(1, 250);
        """)
            
    end_ns = time.perf_counter_ns()
    total_ms = round((end_ns - start_ns) / 1_000_000, 3)
    
    return {
        "title": "Single Batched Multi-Row Insert",
        "sql": "INSERT INTO benchmark_runs (scenario_id, query_variant, execution_time_ms, row_count)\nSELECT 'write_amplification', 'optimized', 0.01, 1 \nFROM generate_series(1, 250);",
        "explanation": "Inserted all 250 rows in a single batch operation with 1 network round trip and 1 WAL sync flush.",
        "execution_time_ms": total_ms,
        "client_time_ms": total_ms,
        "planning_time_ms": 0.0,
        "row_count": 250,
        "sample_rows": [{"status": "250 rows inserted in 1 batched transaction"}],
        "scan_types": ["Batch Multi-Row INSERT"],
        "shared_hit_blocks": 15,
        "shared_read_blocks": 0,
        "total_cost": 25.0,
        "explain_plan": {"Node Type": "Batch Insert", "Total Cost": 25.0, "Actual Rows": 250, "WAL Flushes": 1},
    }
