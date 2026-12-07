import json
import os

collection = {
    "info": {
        "_postman_id": "ddia-lecture-api-collection",
        "name": "DDIA Lecture API - Database Benchmarks & Query Optimization",
        "description": "API collection for university DBMS guest lecture on Designing Data-Intensive Applications. Benchmark 1,000,000+ rows in PostgreSQL across 10 real-world query optimization scenarios.",
        "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"
    },
    "variable": [
        {
            "key": "baseUrl",
            "value": "http://localhost:8000",
            "type": "string"
        }
    ],
    "item": [
        {
            "name": "00 - System & Health",
            "item": [
                {
                    "name": "Health Check",
                    "request": {
                        "method": "GET",
                        "header": [],
                        "url": {
                            "raw": "{{baseUrl}}/api/health",
                            "host": ["{{baseUrl}}"],
                            "path": ["api", "health"]
                        }
                    }
                },
                {
                    "name": "Database Stats & Cache Hit Ratio",
                    "request": {
                        "method": "GET",
                        "header": [],
                        "url": {
                            "raw": "{{baseUrl}}/api/stats",
                            "host": ["{{baseUrl}}"],
                            "path": ["api", "stats"]
                        }
                    }
                },
                {
                    "name": "Reset All Demo Indexes",
                    "request": {
                        "method": "POST",
                        "header": [],
                        "url": {
                            "raw": "{{baseUrl}}/api/indexes/reset",
                            "host": ["{{baseUrl}}"],
                            "path": ["api", "indexes", "reset"]
                        }
                    }
                },
                {
                    "name": "Drop Demo Indexes",
                    "request": {
                        "method": "POST",
                        "header": [],
                        "url": {
                            "raw": "{{baseUrl}}/api/indexes/drop",
                            "host": ["{{baseUrl}}"],
                            "path": ["api", "indexes", "drop"]
                        }
                    }
                }
            ]
        },
        {
            "name": "01 - Named Queries (Slow vs Fast)",
            "item": []
        },
        {
            "name": "02 - Benchmark Comparisons (Speedup Multipliers)",
            "item": []
        },
        {
            "name": "03 - Interactive SQL Console",
            "item": [
                {
                    "name": "Run Custom SQL with EXPLAIN",
                    "request": {
                        "method": "POST",
                        "header": [{"key": "Content-Type", "value": "application/json"}],
                        "body": {
                            "mode": "raw",
                            "raw": json.dumps({
                                "sql": "SELECT status, count(*), sum(total_cents) FROM orders GROUP BY status;",
                                "explain": True,
                                "sample_limit": 10
                            }, indent=2)
                        },
                        "url": {
                            "raw": "{{baseUrl}}/api/query/run",
                            "host": ["{{baseUrl}}"],
                            "path": ["api", "query", "run"]
                        }
                    }
                },
                {
                    "name": "Analytical Summary - Revenue by Tier",
                    "request": {
                        "method": "POST",
                        "header": [{"key": "Content-Type", "value": "application/json"}],
                        "body": {
                            "mode": "raw",
                            "raw": json.dumps({
                                "sql": "SELECT c.tier, count(o.id) as orders_count, round(avg(o.total_cents)/100.0, 2) as avg_order_dollars FROM customers c JOIN orders o ON o.customer_id = c.id GROUP BY c.tier ORDER BY orders_count DESC;",
                                "explain": True,
                                "sample_limit": 10
                            }, indent=2)
                        },
                        "url": {
                            "raw": "{{baseUrl}}/api/query/run",
                            "host": ["{{baseUrl}}"],
                            "path": ["api", "query", "run"]
                        }
                    }
                }
            ]
        }
    ]
}

scenarios = [
    ("exact-lookup", "01. Exact Match Lookup (1M Rows)", "exact_lookup"),
    ("composite-sort", "02. Multi-Column Filtering & Sort", "composite_sort"),
    ("pagination", "03. Deep Pagination Trap (OFFSET vs Keyset)", "deep_pagination"),
    ("n-plus-one", "04. N+1 Query Disaster (101 Roundtrips vs JSON Join)", "n_plus_one"),
    ("foreign-key", "05. Foreign Key Joins (Unindexed vs Indexed)", "unindexed_fk"),
    ("covering-index", "06. Covering Index (Heap Fetch vs Index-Only Scan)", "covering_index"),
    ("jsonb", "07. Document JSONB (String Parse vs GIN Inverted)", "jsonb_gin"),
    ("fuzzy-search", "08. Fuzzy Search (LIKE wildcard vs Trigram GIN)", "fuzzy_trigram"),
    ("partitioning", "09. Horizontal Scaling (Monolithic vs Partition Pruning)", "partition_pruning"),
    ("batch-insert", "10. Write Scalability (250 Autocommits vs 1 Batch)", "batch_insert")
]

# Add named queries
for alias, title, scenario_id in scenarios:
    # Slow
    collection["item"][1]["item"].append({
        "name": f"{title} - SLOW",
        "request": {
            "method": "GET",
            "header": [],
            "url": {
                "raw": f"{{{{baseUrl}}}}/api/queries/{alias}/slow",
                "host": ["{{baseUrl}}"],
                "path": ["api", "queries", alias, "slow"]
            }
        }
    })
    # Fast
    collection["item"][1]["item"].append({
        "name": f"{title} - FAST",
        "request": {
            "method": "GET",
            "header": [],
            "url": {
                "raw": f"{{{{baseUrl}}}}/api/queries/{alias}/fast",
                "host": ["{{baseUrl}}"],
                "path": ["api", "queries", alias, "fast"]
            }
        }
    })

# Add benchmark comparisons
for alias, title, scenario_id in scenarios:
    collection["item"][2]["item"].append({
        "name": f"Compare: {title}",
        "request": {
            "method": "POST",
            "header": [],
            "url": {
                "raw": f"{{{{baseUrl}}}}/api/benchmarks/{scenario_id}/run?variant=both",
                "host": ["{{baseUrl}}"],
                "path": ["api", "benchmarks", scenario_id, "run"],
                "query": [{"key": "variant", "value": "both"}]
            }
        }
    })

os.makedirs("/home/sibshahz/sibfiles/lab/university-lectures/designing-data-int-apps/bruno", exist_ok=True)
out_path = "/home/sibshahz/sibfiles/lab/university-lectures/designing-data-int-apps/bruno/postman_collection.json"
with open(out_path, "w") as f:
    json.dump(collection, f, indent=2)

print(f"Generated Postman/Bruno JSON collection at {out_path} with {len(collection['item'][1]['item']) + len(collection['item'][2]['item']) + 6} endpoints.")
