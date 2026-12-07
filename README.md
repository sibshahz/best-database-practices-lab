# Designing Data-Intensive Applications: Database Management Guest Lecture Suite

A university guest lecture package and interactive demonstration lab for Database Management Systems (DBMS) courses.

Built with **PostgreSQL 16**, **FastAPI (asyncpg)**, and a **zero-dependency interactive presentation deck & benchmarking dashboard**.

---

## 🚀 Quick Start (Single Command)

Make sure Docker and Docker Compose are installed and running.

```bash
docker compose up --build
```

That's it!
- **Presentation Deck**: Open [http://localhost:8000/](http://localhost:8000/) in any modern browser.
- **Live Benchmark Studio**: Open [http://localhost:8000/demo](http://localhost:8000/demo).
- **Backend API Docs (Swagger)**: Open [http://localhost:8000/docs](http://localhost:8000/docs).
- **PostgreSQL Database Direct Access**: Connect via `psql` or DBeaver at `localhost:5432` (User: `postgres`, Password: `postgres`, DB: `ddia_lecture`).

---

## 📦 What's Inside

| Component | Path | Description |
|---|---|---|
| **PostgreSQL 16 Schema & Seed** | `db/init/` | Populates **1,000,000+ orders**, **2,000,000+ items**, **250k customers**, declarative partitioned tables, and GIN/Trigram extensions in ~20 seconds. |
| **FastAPI Benchmark Backend** | `backend/` | High-precision microsecond timing runner, EXPLAIN ANALYZE JSON plan parser, and side-by-side optimization endpoints. |
| **Interactive Presentation Deck** | `frontend/index.html` | 22 curated slides covering storage engines, B-trees vs LSM-trees, cost planner, replication, sharding, and query anti-patterns with keyboard shortcuts. |
| **Live Benchmark Dashboard** | `frontend/demo.html` | Side-by-side slow vs fast benchmark runner with animated speedup badges, latency gauges, and interactive SQL query playground. |
| **Lecture Guide & Notes** | `LECTURE_NOTES.md` | Timing schedule, pedagogical cues, analogies, student discussion questions, and homework challenges. |
| **Comprehensive DB Systems Guide** | [`DATABASE_TYPES_SELECTION_AND_SCALING_TUTORIAL.md`](file:///home/sibshahz/sibfiles/lab/university-lectures/designing-data-int-apps/DATABASE_TYPES_SELECTION_AND_SCALING_TUTORIAL.md) <br> *(Printable PDF: [`DATABASE_TYPES_SELECTION_AND_SCALING_TUTORIAL.pdf`](file:///home/sibshahz/sibfiles/lab/university-lectures/designing-data-int-apps/DATABASE_TYPES_SELECTION_AND_SCALING_TUTORIAL.pdf))* | In-depth 23-page monograph on 10 database paradigms, storage engines (B+ Trees vs LSM vs Columnar), decision frameworks, and scaling architectures. |

---

## ⚡ The 10 Benchmarked Optimization Scenarios

1. **Exact Match Lookup (1 Million Rows)**: Sequential Heap Scan ($O(N)$) vs B-Tree Index Scan ($O(\log N)$).
2. **Multi-Column Filtering & Sorting**: In-memory Quicksort node vs Composite B-Tree direct seek.
3. **The Deep Pagination Trap**: Deep `OFFSET 500,000 LIMIT 20` (discards 500k tuples) vs Keyset Cursor seek (`WHERE id > 500000 LIMIT 20`).
4. **The N+1 Query Disaster**: 101 individual network round trips vs Single SQL Join with `json_agg()`.
5. **Unindexed Foreign Keys**: Hash Join across 1M rows vs Indexed Nested Loop join.
6. **Covering Indexes**: Heap page random I/O vs pure Index-Only Scan (`INCLUDE` clause).
7. **Document / JSONB Queries**: CPU on-the-fly string parsing vs GIN (`jsonb_path_ops`) containment search.
8. **Fuzzy String Matching**: `LIKE '%term%'` full scans vs Trigram GIN inverted index (`pg_trgm`).
9. **Horizontal Scaling & Partition Pruning**: Monolithic 1M table vs Declarative Partitioned table by quarter.
10. **Write Scalability**: 250 autocommit individual transactions (250 WAL fsyncs) vs 1 Batched multi-row insert.

---

## ⌨️ Presentation Keyboard Controls

- **Next Slide**: `→` (Right Arrow), `Space`, or `PageDown`
- **Previous Slide**: `←` (Left Arrow) or `PageUp`
- **First / Last Slide**: `Home` / `End`
- **Grid Overview**: `O` (press again to return)
- **Toggle Fullscreen**: `F`
- **Jump to Live Benchmark**: `D`
- **Shortcuts Modal**: `?`

---

## 🔌 Bruno API Client Collection & Named Queries

A complete, native [Bruno](https://www.usebruno.com/) collection is included in the [`bruno/`](file:///home/sibshahz/sibfiles/lab/university-lectures/designing-data-int-apps/bruno) directory:

### How to Open in Bruno:
1. Open the **Bruno** desktop application.
2. Click **"Open Collection"** and select the `/bruno` folder in this repository.
3. Select the environment **"Local-Docker"** (sets `baseUrl: http://localhost:8000`).
4. Click any request to run and inspect execution times, scan types, and speedup factors directly in Bruno's test runner!

*(Alternatively, import [`bruno/postman_collection.json`](file:///home/sibshahz/sibfiles/lab/university-lectures/designing-data-int-apps/bruno/postman_collection.json) into Postman or Insomnia).*

### Named Query Endpoints (Direct HTTP GET):
Each query optimization scenario has dedicated endpoints returning execution time in JSON and custom response headers (`X-Execution-Time-Ms`, `X-Scan-Type`, `X-Row-Count`):

| Optimization Concept | Slow Query Route (Unoptimized) | Fast Query Route (Optimized) |
|---|---|---|
| **Exact Match (1M Rows)** | `GET /api/queries/exact-lookup/slow` | `GET /api/queries/exact-lookup/fast` |
| **Composite Sort** | `GET /api/queries/composite-sort/slow` | `GET /api/queries/composite-sort/fast` |
| **Deep Pagination** | `GET /api/queries/pagination/slow` | `GET /api/queries/pagination/fast` |
| **N+1 Query Loop** | `GET /api/queries/n-plus-one/slow` | `GET /api/queries/n-plus-one/fast` |
| **Foreign Key Joins** | `GET /api/queries/foreign-key/slow` | `GET /api/queries/foreign-key/fast` |
| **Covering Index** | `GET /api/queries/covering-index/slow` | `GET /api/queries/covering-index/fast` |
| **JSONB Document Search** | `GET /api/queries/jsonb/slow` | `GET /api/queries/jsonb/fast` |
| **Trigram Text Search** | `GET /api/queries/fuzzy-search/slow` | `GET /api/queries/fuzzy-search/fast` |
| **Partition Pruning** | `GET /api/queries/partitioning/slow` | `GET /api/queries/partitioning/fast` |
| **Batch Write Throughput** | `GET /api/queries/batch-insert/slow` | `GET /api/queries/batch-insert/fast` |

---

## 🛠️ Verification & Automated Tests

To run the automated backend test suite verifying all benchmark routes and named endpoints:

```bash
docker compose exec backend pytest tests/test_api.py -v
```

Or run locally with Python:

```bash
cd backend
pip install -r requirements.txt
pytest ../tests/test_api.py -v
```

