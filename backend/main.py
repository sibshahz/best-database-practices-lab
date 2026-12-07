import os
import time
import logging
from typing import Dict, Any, List, Optional
from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from database import get_db_pool, close_db_pool, execute_timed_query
from benchmarks import BENCHMARKS, run_scenario_variant

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("ddia.api")

app = FastAPI(
    title="Designing Data-Intensive Applications: DBMS Lecture API",
    description="Interactive database performance benchmark backend comparing 10 real-world query optimization scenarios across 1M+ rows in PostgreSQL.",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CustomQueryRequest(BaseModel):
    sql: str
    explain: bool = True
    sample_limit: int = 25


@app.on_event("startup")
async def startup_event():
    logger.info("Initializing database connection pool...")
    try:
        await get_db_pool()
        logger.info("Database pool initialized successfully.")
    except Exception as e:
        logger.warning(f"Could not connect to database on startup (will retry on request): {e}")


@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Closing database pool...")
    await close_db_pool()


@app.get("/api/health")
async def health_check():
    try:
        pool = await get_db_pool()
        async with pool.acquire() as conn:
            pg_version = await conn.fetchval("SELECT version();")
            total_orders = await conn.fetchval("SELECT count(*) FROM orders;")
        return {
            "status": "healthy",
            "database": "connected",
            "postgres_version": pg_version,
            "orders_count": total_orders
        }
    except Exception as e:
        return {
            "status": "degraded",
            "database": "disconnected",
            "error": str(e)
        }


@app.get("/api/stats")
async def get_system_stats():
    pool = await get_db_pool()
    async with pool.acquire() as conn:
        # Table row counts
        customers_cnt = await conn.fetchval("SELECT count(*) FROM customers;")
        products_cnt = await conn.fetchval("SELECT count(*) FROM products;")
        orders_cnt = await conn.fetchval("SELECT count(*) FROM orders;")
        items_cnt = await conn.fetchval("SELECT count(*) FROM order_items;")
        reviews_cnt = await conn.fetchval("SELECT count(*) FROM product_reviews;")
        partitioned_cnt = await conn.fetchval("SELECT count(*) FROM orders_partitioned;")

        # Total database size
        db_size = await conn.fetchval("SELECT pg_size_pretty(pg_database_size(current_database()));")

        # Table sizes breakdown
        table_sizes = await conn.fetch("""
            SELECT
                relname AS table_name,
                pg_size_pretty(pg_total_relation_size(relid)) AS total_size,
                pg_size_pretty(pg_relation_size(relid)) AS table_size,
                pg_size_pretty(pg_indexes_size(relid)) AS indexes_size
            FROM pg_catalog.pg_statio_user_tables
            ORDER BY pg_total_relation_size(relid) DESC;
        """)

        # Cache hit ratio
        cache_stat = await conn.fetchrow("""
            SELECT
                sum(heap_blks_read) as heap_read,
                sum(heap_blks_hit)  as heap_hit,
                round((sum(heap_blks_hit)::numeric / nullif(sum(heap_blks_hit) + sum(heap_blks_read), 0) * 100)::numeric, 2) as ratio
            FROM pg_statio_user_tables;
        """)

    return {
        "database_size": db_size,
        "row_counts": {
            "customers": customers_cnt,
            "products": products_cnt,
            "orders": orders_cnt,
            "order_items": items_cnt,
            "product_reviews": reviews_cnt,
            "orders_partitioned": partitioned_cnt,
            "total_records": customers_cnt + products_cnt + orders_cnt + items_cnt + reviews_cnt + partitioned_cnt
        },
        "buffer_cache_hit_ratio_pct": float(cache_stat["ratio"] or 0.0),
        "table_sizes": [dict(r) for r in table_sizes]
    }


@app.get("/api/benchmarks")
async def list_benchmarks():
    summaries = []
    for bid, b in BENCHMARKS.items():
        summaries.append({
            "id": b["id"],
            "title": b["title"],
            "category": b["category"],
            "ddia_chapter": b["ddia_chapter"],
            "concept": b["concept"],
            "description": b["description"],
            "unoptimized_title": b["unoptimized"]["title"],
            "optimized_title": b["optimized"]["title"],
            "takeaway": b["takeaway"]
        })
    return summaries


@app.get("/api/benchmarks/{scenario_id}")
async def get_benchmark_details(scenario_id: str):
    if scenario_id not in BENCHMARKS:
        raise HTTPException(status_code=404, detail=f"Scenario '{scenario_id}' not found.")
    return BENCHMARKS[scenario_id]


@app.post("/api/benchmarks/{scenario_id}/run")
async def run_benchmark(scenario_id: str, variant: str = Query("both", regex="^(both|unoptimized|optimized)$")):
    if scenario_id not in BENCHMARKS:
        raise HTTPException(status_code=404, detail=f"Scenario '{scenario_id}' not found.")

    scenario = BENCHMARKS[scenario_id]
    result: Dict[str, Any] = {
        "scenario_id": scenario_id,
        "title": scenario["title"],
        "concept": scenario["concept"],
        "ddia_chapter": scenario["ddia_chapter"],
        "takeaway": scenario["takeaway"],
    }

    unopt_res = None
    opt_res = None

    if variant in ("both", "unoptimized"):
        logger.info(f"Running unoptimized variant for {scenario_id}...")
        unopt_res = await run_scenario_variant(scenario, "unoptimized")
        result["unoptimized"] = unopt_res

    if variant in ("both", "optimized"):
        logger.info(f"Running optimized variant for {scenario_id}...")
        opt_res = await run_scenario_variant(scenario, "optimized")
        result["optimized"] = opt_res

    # Calculate speedup metrics if both variants were run
    if unopt_res and opt_res:
        t_unopt = max(unopt_res["execution_time_ms"], 0.001)
        t_opt = max(opt_res["execution_time_ms"], 0.001)
        
        speedup_mult = round(t_unopt / t_opt, 1)
        pct_reduction = round(((t_unopt - t_opt) / t_unopt) * 100.0, 1)
        
        result["speedup"] = {
            "multiplier": f"{speedup_mult}x faster",
            "percent_faster": f"{pct_reduction}%",
            "latency_reduction_ms": round(t_unopt - t_opt, 2),
            "unoptimized_ms": t_unopt,
            "optimized_ms": t_opt
        }

    return result


ALIAS_MAP = {
    "pagination": "deep_pagination",
    "exact-lookup": "exact_lookup",
    "composite-sort": "composite_sort",
    "n-plus-one": "n_plus_one",
    "foreign-key": "unindexed_fk",
    "covering-index": "covering_index",
    "jsonb": "jsonb_gin",
    "fuzzy-search": "fuzzy_trigram",
    "partitioning": "partition_pruning",
    "batch-insert": "batch_insert",
}


@app.get("/api/queries/{query_name}/slow")
async def get_slow_query(query_name: str, response: Response):
    scenario_id = ALIAS_MAP.get(query_name, query_name)
    if scenario_id not in BENCHMARKS:
        raise HTTPException(status_code=404, detail=f"Query '{query_name}' not found. Available aliases: {list(ALIAS_MAP.keys())}")
    
    res = await run_scenario_variant(BENCHMARKS[scenario_id], "unoptimized")
    response.headers["X-Execution-Time-Ms"] = str(res["execution_time_ms"])
    response.headers["X-Scan-Type"] = ", ".join(res.get("scan_types", []))
    response.headers["X-Row-Count"] = str(res.get("row_count", 0))
    return {
        "scenario": scenario_id,
        "variant": "unoptimized (slow)",
        "execution_time_ms": res["execution_time_ms"],
        "client_time_ms": res["client_time_ms"],
        "scan_types": res["scan_types"],
        "row_count": res["row_count"],
        "total_cost": res["total_cost"],
        "shared_hit_blocks": res["shared_hit_blocks"],
        "shared_read_blocks": res["shared_read_blocks"],
        "sql": res["sql"],
        "explanation": res["explanation"],
        "sample_rows": res["sample_rows"],
    }


@app.get("/api/queries/{query_name}/fast")
async def get_fast_query(query_name: str, response: Response):
    scenario_id = ALIAS_MAP.get(query_name, query_name)
    if scenario_id not in BENCHMARKS:
        raise HTTPException(status_code=404, detail=f"Query '{query_name}' not found. Available aliases: {list(ALIAS_MAP.keys())}")
    
    res = await run_scenario_variant(BENCHMARKS[scenario_id], "optimized")
    response.headers["X-Execution-Time-Ms"] = str(res["execution_time_ms"])
    response.headers["X-Scan-Type"] = ", ".join(res.get("scan_types", []))
    response.headers["X-Row-Count"] = str(res.get("row_count", 0))
    return {
        "scenario": scenario_id,
        "variant": "optimized (fast)",
        "execution_time_ms": res["execution_time_ms"],
        "client_time_ms": res["client_time_ms"],
        "scan_types": res["scan_types"],
        "row_count": res["row_count"],
        "total_cost": res["total_cost"],
        "shared_hit_blocks": res["shared_hit_blocks"],
        "shared_read_blocks": res["shared_read_blocks"],
        "sql": res["sql"],
        "explanation": res["explanation"],
        "sample_rows": res["sample_rows"],
    }


@app.get("/api/queries/{query_name}/compare")
async def get_compare_query(query_name: str, response: Response):
    scenario_id = ALIAS_MAP.get(query_name, query_name)
    return await run_benchmark(scenario_id, variant="both")



@app.post("/api/query/run")
async def run_custom_query(payload: CustomQueryRequest):
    sql = payload.sql.strip()
    if not sql:
        raise HTTPException(status_code=400, detail="SQL query string cannot be empty.")
    
    # Simple safety guard: disallow destructive drop database in demo
    lower = sql.lower()
    if "drop database" in lower or "drop user" in lower:
        raise HTTPException(status_code=403, detail="Destructive database operations are disabled.")

    try:
        res = await execute_timed_query(sql, fetch_rows=True, sample_limit=payload.sample_limit)
        return {
            "sql": sql,
            "execution_time_ms": res["execution_time_ms"],
            "client_time_ms": res["client_time_ms"],
            "planning_time_ms": res["planning_time_ms"],
            "row_count": res["row_count"],
            "sample_rows": res["sample_rows"],
            "scan_types": res["scan_types"],
            "shared_hit_blocks": res["shared_hit_blocks"],
            "shared_read_blocks": res["shared_read_blocks"],
            "explain_plan": res["explain_plan"],
        }
    except Exception as e:
        logger.error(f"Error executing custom query: {e}")
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/indexes/reset")
async def reset_all_indexes():
    pool = await get_db_pool()
    queries = [
        "CREATE INDEX IF NOT EXISTS idx_orders_tracking_number ON orders (tracking_number);",
        "CREATE INDEX IF NOT EXISTS idx_orders_cust_status_created ON orders (customer_id, status, created_at DESC);",
        "CREATE INDEX IF NOT EXISTS idx_orders_customer_id ON orders (customer_id);",
        "CREATE INDEX IF NOT EXISTS idx_orders_date_covering ON orders (order_date) INCLUDE (status, total_cents);",
        "CREATE INDEX IF NOT EXISTS idx_orders_payload_gin ON orders USING GIN (payload jsonb_path_ops);",
        "CREATE INDEX IF NOT EXISTS idx_reviews_trgm ON product_reviews USING GIN (review_text gin_trgm_ops);",
        "CREATE INDEX IF NOT EXISTS idx_customers_email ON customers (email);",
        "CREATE INDEX IF NOT EXISTS idx_order_items_order_id ON order_items (order_id);"
    ]
    created = []
    async with pool.acquire() as conn:
        for q in queries:
            await conn.execute(q)
            created.append(q)
    return {"status": "success", "indexes_created": len(created), "details": created}


@app.post("/api/indexes/drop")
async def drop_all_indexes():
    pool = await get_db_pool()
    queries = [
        "DROP INDEX IF EXISTS idx_orders_tracking_number;",
        "DROP INDEX IF EXISTS idx_orders_cust_status_created;",
        "DROP INDEX IF EXISTS idx_orders_customer_id;",
        "DROP INDEX IF EXISTS idx_orders_date_covering;",
        "DROP INDEX IF EXISTS idx_orders_payload_gin;",
        "DROP INDEX IF EXISTS idx_reviews_trgm;",
        "DROP INDEX IF EXISTS idx_customers_email;",
        "DROP INDEX IF EXISTS idx_order_items_order_id;"
    ]
    dropped = []
    async with pool.acquire() as conn:
        for q in queries:
            await conn.execute(q)
            dropped.append(q)
    return {"status": "success", "indexes_dropped": len(dropped), "details": dropped}


# Mount static files for slides and demo dashboard
frontend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend"))
if os.path.exists(frontend_dir):
    app.mount("/static", StaticFiles(directory=frontend_dir), name="static")

@app.get("/")
async def root():
    index_path = os.path.join(frontend_dir, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "Designing Data-Intensive Applications API is running. Slides available at /static/index.html"}

@app.get("/demo")
async def demo():
    demo_path = os.path.join(frontend_dir, "demo.html")
    if os.path.exists(demo_path):
        return FileResponse(demo_path)
    return {"message": "Benchmark UI available at /static/demo.html"}
