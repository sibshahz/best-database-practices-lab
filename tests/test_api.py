import pytest
import httpx

BASE_URL = "http://localhost:8000"


def test_health():
    with httpx.Client(base_url=BASE_URL, timeout=30.0) as client:
        resp = client.get("/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "healthy"
        assert data["database"] == "connected"
        assert data["orders_count"] >= 1000000


def test_stats():
    with httpx.Client(base_url=BASE_URL, timeout=30.0) as client:
        resp = client.get("/api/stats")
        assert resp.status_code == 200
        data = resp.json()
        assert "database_size" in data
        assert data["row_counts"]["orders"] >= 1000000
        assert data["row_counts"]["order_items"] >= 2000000
        assert data["row_counts"]["customers"] >= 250000
        assert "buffer_cache_hit_ratio_pct" in data


def test_benchmarks_list():
    with httpx.Client(base_url=BASE_URL, timeout=30.0) as client:
        resp = client.get("/api/benchmarks")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 10
        scenario_ids = [b["id"] for b in data]
        assert "exact_lookup" in scenario_ids
        assert "deep_pagination" in scenario_ids
        assert "n_plus_one" in scenario_ids
        assert "partition_pruning" in scenario_ids


def test_run_deep_pagination_benchmark():
    with httpx.Client(base_url=BASE_URL, timeout=60.0) as client:
        resp = client.post("/api/benchmarks/deep_pagination/run")
        assert resp.status_code == 200
        data = resp.json()
        assert "unoptimized" in data
        assert "optimized" in data
        assert "speedup" in data
        assert data["unoptimized"]["execution_time_ms"] > 0
        assert data["optimized"]["execution_time_ms"] > 0
        assert data["optimized"]["execution_time_ms"] <= data["unoptimized"]["execution_time_ms"]


def test_run_custom_query():
    with httpx.Client(base_url=BASE_URL, timeout=30.0) as client:
        resp = client.post(
            "/api/query/run",
            json={"sql": "SELECT status, count(*) FROM orders GROUP BY status;"}
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["row_count"] > 0
        assert data["execution_time_ms"] > 0
        assert len(data["sample_rows"]) > 0


def test_static_routes():
    with httpx.Client(base_url=BASE_URL, timeout=30.0) as client:
        resp_index = client.get("/")
        assert resp_index.status_code == 200
        assert "Designing Data-Intensive Applications" in resp_index.text

        resp_demo = client.get("/demo")
        assert resp_demo.status_code == 200
        assert "Live Database Benchmark Studio" in resp_demo.text


def test_named_query_endpoints():
    with httpx.Client(base_url=BASE_URL, timeout=30.0) as client:
        # Test Fast Pagination
        resp_fast = client.get("/api/queries/pagination/fast")
        assert resp_fast.status_code == 200
        data_fast = resp_fast.json()
        assert data_fast["variant"] == "optimized (fast)"
        assert data_fast["execution_time_ms"] > 0
        assert "X-Execution-Time-Ms" in resp_fast.headers
        assert "X-Scan-Type" in resp_fast.headers

        # Test Slow Pagination
        resp_slow = client.get("/api/queries/pagination/slow")
        assert resp_slow.status_code == 200
        data_slow = resp_slow.json()
        assert data_slow["variant"] == "unoptimized (slow)"
        assert data_slow["execution_time_ms"] > 0
        assert "X-Execution-Time-Ms" in resp_slow.headers

        # Fast pagination should take less time than slow pagination
        assert data_fast["execution_time_ms"] <= data_slow["execution_time_ms"]

