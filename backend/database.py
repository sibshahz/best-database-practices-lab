import os
import time
import json
import logging
from typing import Any, Dict, List, Optional, Tuple
import asyncpg

logger = logging.getLogger("ddia.database")

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "postgres")
DB_NAME = os.getenv("DB_NAME", "ddia_lecture")

_pool: Optional[asyncpg.Pool] = None


async def get_db_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        logger.info(f"Connecting to database at {DB_HOST}:{DB_PORT}/{DB_NAME}...")
        _pool = await asyncpg.create_pool(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME,
            min_size=5,
            max_size=25,
            command_timeout=60,
        )
    return _pool


async def close_db_pool():
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None


async def _execute_on_conn(
    conn: asyncpg.Connection,
    sql: str,
    params: List[Any],
    fetch_rows: bool,
    sample_limit: int,
) -> Dict[str, Any]:
    # 1. First run the actual query to measure client-perceived execution time
    start_ns = time.perf_counter_ns()
    records = []
    if fetch_rows:
        try:
            records = await conn.fetch(sql, *params)
            row_count = len(records)
        except Exception:
            status = await conn.execute(sql, *params)
            row_count = 0
    else:
        status = await conn.execute(sql, *params)
        row_count = 0
    end_ns = time.perf_counter_ns()
    client_time_ms = round((end_ns - start_ns) / 1_000_000, 3)

    # 2. Run EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
    explain_sql = f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {sql}"
    explain_json = None
    plan_node = {}
    planning_time_ms = 0.0
    exec_time_ms = client_time_ms
    shared_hit = 0
    shared_read = 0
    scan_types = []

    try:
        explain_res = await conn.fetchval(explain_sql, *params)
        if explain_res:
            if isinstance(explain_res, str):
                explain_data = json.loads(explain_res)
            else:
                explain_data = explain_res
            
            if isinstance(explain_data, list) and len(explain_data) > 0:
                plan_wrapper = explain_data[0]
                plan_node = plan_wrapper.get("Plan", {})
                planning_time_ms = plan_wrapper.get("Planning Time", 0.0)
                exec_time_ms = plan_wrapper.get("Execution Time", client_time_ms)
                
                def traverse_plan(node):
                    nonlocal shared_hit, shared_read
                    if not isinstance(node, dict):
                        return
                    ntype = node.get("Node Type")
                    if ntype and ntype not in scan_types:
                        scan_types.append(ntype)
                    shared_hit += node.get("Shared Hit Blocks", 0)
                    shared_read += node.get("Shared Read Blocks", 0)
                    for child in node.get("Plans", []):
                        traverse_plan(child)

                traverse_plan(plan_node)
                explain_json = plan_wrapper
    except Exception as e:
        logger.warning(f"Could not compute EXPLAIN plan: {e}")

    # Format sample records for JSON response
    sample_rows = []
    for r in records[:sample_limit]:
        row_dict = {}
        for k, v in dict(r).items():
            if hasattr(v, "isoformat"):
                row_dict[k] = v.isoformat()
            elif isinstance(v, (dict, list, int, float, str, bool)) or v is None:
                row_dict[k] = v
            else:
                row_dict[k] = str(v)
        sample_rows.append(row_dict)

    return {
        "execution_time_ms": exec_time_ms,
        "client_time_ms": client_time_ms,
        "planning_time_ms": planning_time_ms,
        "row_count": row_count,
        "sample_rows": sample_rows,
        "scan_types": scan_types,
        "shared_hit_blocks": shared_hit,
        "shared_read_blocks": shared_read,
        "total_cost": plan_node.get("Total Cost", 0.0) if plan_node else 0.0,
        "explain_plan": explain_json,
    }


async def execute_timed_query(
    sql: str,
    params: Optional[List[Any]] = None,
    fetch_rows: bool = True,
    sample_limit: int = 10,
    conn: Optional[asyncpg.Connection] = None,
) -> Dict[str, Any]:
    """
    Executes a query, measures execution time with microsecond accuracy,
    and runs EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) to extract planner details.
    Reuses provided connection to preserve per-transaction settings (e.g. SET LOCAL).
    """
    params = params or []
    if conn is not None:
        return await _execute_on_conn(conn, sql, params, fetch_rows, sample_limit)

    pool = await get_db_pool()
    async with pool.acquire() as c:
        return await _execute_on_conn(c, sql, params, fetch_rows, sample_limit)
