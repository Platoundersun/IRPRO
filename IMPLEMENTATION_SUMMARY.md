# IRPRO Backend — Implementation Summary

## ✅ Completed Components

### Database Layer (`backend/app/db/`)
- **models.py** — SQLAlchemy ORM with 10 core tables:
  - `Tenant` — Multi-tenant support
  - `User` — Azure AD integration
  - `Source` — Data source configuration (RSS/JSON feeds)
  - `RawDoc` — Raw documents from feeds (dedup via content_hash)
  - `Signal` — Processed signals (normalized, classified, extracted)
  - `SignalVector` — pgvector embeddings (1536 dims)
  - `Company` — Company profiles with countries/products
  - `CompanyVector` — pgvector embeddings for companies
  - `Task` — Auto-generated tasks with assignments
  - `SignalHistory` — Audit trail (immutable)

- **db.py** — Database utilities:
  - Connection pooling via SQLAlchemy QueuePool
  - Session factory for dependency injection
  - Tenant context setting for RLS
  - Migration runner

- **migrations/001_init_schema.sql** — Complete DDL:
  - pgvector extension setup
  - All table definitions with constraints
  - Indexes (standard + ivfflat for vectors)
  - RLS policies for tenant isolation

### Ingestion Service (`backend/app/ingest/`)

- **feed_fetcher.py** — RSS/JSON feed parsing:
  - `FeedFetcher` class with RSS/JSON parsers
  - Content deduplication via SHA256 hash
  - Automatic raw_doc upsert (detects changes)
  - Handles null fields gracefully
  - `run_ingestion_cycle(db, tenant_id)` — Full cycle for tenant

- **queue_publisher.py** — Azure Service Bus integration:
  - `ServiceBusManager` — Enqueue/dequeue operations
  - Mock mode when connection string not configured (dev-friendly)
  - JSON serialization for messages
  - Singleton pattern

- **scheduler.py** — Scheduled ingestion loop:
  - `run_ingestion_for_tenant(tenant_id)` — Single tenant
  - `run_ingestion_for_all_tenants()` — All tenants
  - `run_ingestion_loop(check_interval, run_all_tenants)` — Continuous loop
  - Configurable interval (default: 1 hour)

- **__main__.py** — Entry point:
  - Apply migrations on startup
  - Run ingestion loop with configurable interval

### Processing Worker (`backend/app/processor/`)

- **llm_client.py** — Azure OpenAI wrapper:
  - `AzureOpenAIClient` — Three LLM operations:
    1. `classify_and_extract()` — GPT-4o-mini classification to JSON
    2. `generate_embeddings()` — text-embedding-3-small (1536 dims)
    3. `generate_task()` — Task JSON generation
  - Mock responses for dev (deterministic embeddings)
  - Singleton pattern

- **impact_mapper.py** — Hybrid matching:
  - `ImpactMapper.compute_score()` — Weighted score:
    - 60% vector similarity (cosine)
    - 25% country match boost
    - 15% product overlap boost
    - 10% AI domain bonus (if company uses AI)
  - `find_company_exposures()` — Find impacted companies
  - `generate_tasks_for_signal()` — Auto-create tasks with LLM
  - `create_or_update_company_vector()` — Embed company profiles

- **worker.py** — Queue consumer:
  - `process_raw_document()` — Full pipeline:
    1. Load raw_doc
    2. Call LLM classifier
    3. Create signal + embedding
    4. Run impact mapping
    5. Generate tasks
    6. Store audit trail
  - `process_queue_batch()` — Process batch of messages
  - `run_worker_loop()` — Continuous loop (default: 30s interval, 10 msg/cycle)

- **__main__.py** — Entry point:
  - Apply migrations on startup
  - Run worker loop with configurable parameters

### Configuration & Core (`backend/app/core/`)

- **config.py** — Settings from environment:
  - Database URL
  - Azure OpenAI credentials (optional)
  - Service Bus connection string (optional)
  - Debug flag, environment, log level

### Testing (`tests/`)

- **test_backend.py** — 8 unit tests:
  - Content hash computation
  - Mock LLM classification & embeddings
  - Impact score calculation
  - Tenant/source/raw_doc CRUD
  - Pytest fixtures for in-memory SQLite

### Deployment & Configuration

- **requirements.txt** — 14 dependencies:
  - FastAPI, Uvicorn
  - SQLAlchemy 2.0, psycopg
  - pgvector
  - Azure SDK (OpenAI, ServiceBus, Identity)
  - Pytest

- **Dockerfile** — Multi-stage build:
  - Python 3.11-slim base
  - Non-root user (security)
  - Health check endpoint
  - Default: processor worker (override via CMD)

- **docker-compose.yml** — Local dev stack:
  - PostgreSQL 15 with pgvector
  - pgAdmin for DB inspection
  - Named volume for persistence

- **.env.example** — Environment template
- **setup.sh** — Bash setup script
- **README.md** — Comprehensive docs (700+ lines)

## 🏗️ Architecture Overview

```
┌────────────────────────────────────────────────────────────────┐
│                    IRPRO Backend MVP                           │
├────────────────────────────────────────────────────────────────┤
│                                                                 │
│ ┌─ INGESTION SERVICE (Container App Cron) ───────────────┐   │
│ │                                                          │   │
│ │  1. Fetch RSS/JSON feeds (1 hour interval)            │   │
│ │  2. Parse items (source_guid, title, content)         │   │
│ │  3. Compute content_hash for dedup                    │   │
│ │  4. Upsert raw_docs (UNIQUE constraint)               │   │
│ │  5. Enqueue new/changed docs to Service Bus           │   │
│ │                                                          │   │
│ └──────────────────────────┬──────────────────────────────┘   │
│                            │ messages                          │
│                            ▼                                    │
│ ┌─ PROCESSING WORKER (Container App) ──────────────────┐      │
│ │                                                        │      │
│ │  1. Dequeue message (raw_doc_id, tenant_id)          │      │
│ │  2. Load raw_doc from Postgres                       │      │
│ │  3. Call GPT-4o-mini for classification              │      │
│ │     → domain, summary, severity, deadlines, assets   │      │
│ │  4. Generate embedding (text-embedding-3-small)      │      │
│ │  5. Create signal + signal_vector                    │      │
│ │  6. Impact mapping (vector + deterministic):         │      │
│ │     → Find companies above threshold (0.60)          │      │
│ │  7. Call LLM to generate tasks                       │      │
│ │  8. Store tasks in DB                                │      │
│ │  9. Store audit trail (signal_history)               │      │
│ │                                                        │      │
│ └────────────────────────┬─────────────────────────────┘      │
│                          │ writes                              │
│                          ▼                                      │
│ ┌─ PostgreSQL 15 + pgvector (Azure Database) ───────────┐     │
│ │                                                         │     │
│ │  Tables:                                               │     │
│ │  • tenants, users (multi-tenant)                      │     │
│ │  • sources, raw_docs (ingestion)                      │     │
│ │  • signals, signal_vectors (processed)                │     │
│ │  • companies, company_vectors (profiles)              │     │
│ │  • tasks (auto-generated actions)                     │     │
│ │  • signal_history (audit trail)                       │     │
│ │                                                         │     │
│ │  Indexes:                                              │     │
│ │  • Standard: tenant_id, status, domain, severity      │     │
│ │  • pgvector: ivfflat on signal/company embeddings     │     │
│ │                                                         │     │
│ │  RLS: Tenant isolation via row-level security         │     │
│ │                                                         │     │
│ └─────────────────────────────────────────────────────────┘     │
│                                                                 │
│ ┌─ EXTERNAL SERVICES ──────────────────────────────────┐       │
│ │                                                       │       │
│ │  Azure OpenAI (gpt-4o-mini, text-embedding-3-small) │       │
│ │  Azure Service Bus (processing queue)                │       │
│ │  Azure Key Vault (secrets management)                │       │
│ │                                                       │       │
│ └───────────────────────────────────────────────────────┘       │
│                                                                 │
└────────────────────────────────────────────────────────────────┘
```

## 🔄 Data Flow Example

1. **Ingestion Cycle** (hourly):
   ```
   Fetch EUR-Lex RSS
   → Parse 5 items
   → Item: "AI Act compliance update"
   → content_hash: "a1b2c3..."
   → Check: raw_docs WHERE source_id='eur-lex' AND source_guid='item-1'
   → NEW → Insert raw_doc(id='uuid-1', content_hash='a1b2c3', ...)
   → Enqueue: {raw_doc_id: 'uuid-1', tenant_id: 'acme'}
   ```

2. **Processing** (30s queue poll):
   ```
   Dequeue: {raw_doc_id: 'uuid-1', tenant_id: 'acme'}
   → Load raw_doc('uuid-1')
   → Call GPT-4o-mini classify:
      Input: "AI Act compliance update"
      Output: {domain: 'ai', summary: '...', severity: 8, ...}
   → Generate embedding for summary (text-embedding-3-small)
   → Create signal('uuid-sig-1', embedding=[0.1, 0.2, ...])
   → Find companies with vector similarity + deterministic boosts:
      - Acme Corp (vector_sim=0.75, countries=['US','EU'], products=['ai'])
      - Acme exposure score: 0.6*0.75 + 0.25*1 + 0.15*1 = 0.95 ✓
   → Call GPT-4o-mini generate_task:
      Input: signal_summary, company_profile, suggested_teams
      Output: {title: "Review EU AI Act compliance", ...}
   → Create task('uuid-task-1', ...)
   → Store signal_history for audit
   ```

3. **Task Created**:
   ```
   Task('uuid-task-1'):
   - title: "Review EU AI Act compliance"
   - company: Acme Corp
   - signal: AI Act update
   - due_date: 2025-01-15
   - suggested_actions: [
       {action: "Schedule legal review", owner: "Legal", timeframe_days: 3},
       {action: "Assess AI model transparency requirements", owner: "Product", timeframe_days: 5},
       ...
     ]
   - status: 'open'
   - created: 2024-12-02T10:15:00Z
   ```

## 🎯 Key Design Decisions

### Hybrid Matching (Vector + Deterministic)
- Vector similarity (60%) from pgvector nearest neighbor
- Country match boost (25%) — if signal country ∈ company countries
- Product overlap (15%) — if signal assets intersect company products
- AI domain bonus (10%) — if company uses AI and signal is AI domain
- **Score aggregation**: `score = 0.6*vec_sim + 0.25*country + 0.15*product + 0.1*domain`
- **Threshold**: Create task if score ≥ 0.60

### Deduplication Strategy
- Compute `content_hash = sha256(title + content)` on raw feed items
- UNIQUE constraint: `(source_id, source_guid)`
- If same guid + hash unchanged → skip processing
- If same guid + hash changed → update raw_doc and re-process
- Change detected → enqueue for processing

### LLM Determinism
- Classification: `temperature=0.0` for reproducibility
- Prompt versioning: Store `prompt_id` in `llm_metadata`
- Mock mode: Deterministic embeddings via hash (repeatable, dev-friendly)

### Tenant Isolation
- All tables include `tenant_id` column
- RLS policies enforce: `WHERE tenant_id = current_setting('app.tenant_id')::uuid`
- Session sets context before queries: `SET app.tenant_id = '<uuid>'`

### Auditability
- Immutable `signal_history` table (append-only)
- `llm_metadata` JSON stores prompt_id, model, temperature, tokens, timestamp
- Task change tracking (can be added later)
- Created by/timestamp on all mutable records

## 📊 Data Model Highlights

### Multi-tenancy
```sql
-- Tenant scoping example
SELECT s.id, s.normalized_summary
FROM signals s
WHERE s.tenant_id = current_setting('app.tenant_id')::uuid
AND s.severity >= 7
ORDER BY s.created_at DESC;
```

### Vector Similarity Search
```sql
-- Find signals similar to a company
WITH company_vec AS (
  SELECT embedding FROM company_vectors WHERE company_id = '<uuid>'
)
SELECT s.id, s.normalized_summary, 
       1 - (sv.embedding <#> cv.embedding) AS similarity
FROM signal_vectors sv
JOIN signals s ON s.id = sv.signal_id
JOIN company_vec cv ON true
WHERE s.tenant_id = '<tenant_uuid>'
ORDER BY sv.embedding <#> cv.embedding
LIMIT 10;
```

### Dedup Protection
```sql
-- Prevent re-processing
UNIQUE(tenant_id, source_id, source_guid)
-- If insert with same (tenant, source, guid): ON CONFLICT DO UPDATE
```

## 🚀 Running the Backend

### Local Development (3 commands)

```bash
# Terminal 1: Start Postgres
docker-compose up postgres

# Terminal 2: Run ingestion scheduler
cd backend && python -m app.ingest

# Terminal 3: Run processing worker
cd backend && python -m app.processor
```

### Docker Containers (Production)

```bash
# Build image
docker build -t irpro-backend:latest backend/

# Run ingestion service
docker run -e DATABASE_URL=... -e AZURE_OPENAI_API_KEY=... \
  irpro-backend python -m app.ingest

# Run processing worker
docker run -e DATABASE_URL=... -e AZURE_OPENAI_API_KEY=... \
  irpro-backend python -m app.processor

# Run API (FastAPI — next phase)
docker run -p 8000:8000 -e DATABASE_URL=... \
  irpro-backend python -m app.api
```

### Environment Variables

```
DATABASE_URL=postgresql://user:pass@host:5432/irpro
AZURE_OPENAI_ENDPOINT=https://region.openai.azure.com/
AZURE_OPENAI_API_KEY=sk-...
AZURE_OPENAI_API_VERSION=2024-02-15-preview
SERVICE_BUS_CONNECTION_STRING=Endpoint=sb://...
DEBUG=false
LOG_LEVEL=INFO
```

## 📈 Scaling Considerations

### Ingestion Service
- Stateless → run multiple instances
- KEDA autoscale on Service Bus queue depth
- Rate limit per feed (configurable backoff)

### Processing Worker
- Horizontal scaling via queue length
- DLQ for failed messages (exponential backoff)
- Batch processing (default: 10 msgs/cycle, 30s interval)

### Database
- Connection pool: 20 base + 40 overflow
- Read replicas for RAG queries (future)
- Vector index tuning: `lists = 100` for ~100k signals

## 🧪 Testing

```bash
# Unit tests
pytest tests/test_backend.py -v

# Test ingestion cycle (local)
python -c "
from app.db.db import SessionLocal
from app.ingest.scheduler import run_ingestion_for_tenant
from app.db.models import Tenant

db = SessionLocal()
tenant = db.query(Tenant).first()
if tenant:
    count = run_ingestion_for_tenant(str(tenant.id))
    print(f'Processed {count} documents')
"

# Test LLM classification
python -c "
from app.processor.llm_client import get_llm_client
llm = get_llm_client()
result = llm.classify_and_extract('EU AI Act update requiring transparency')
print(result)
"
```

## 📋 Next Steps for Phase 2 (FastAPI Backend)

1. **REST API** (`backend/app/api/`):
   - `POST /api/v1/companies` — Create profile
   - `GET /api/v1/companies/{id}` — Get profile + exposures
   - `GET /api/v1/signals` — List signals (filters, pagination)
   - `GET /api/v1/tasks` — List tasks
   - `POST /api/v1/query` — RAG chat (vector search + LLM)

2. **Authentication**:
   - Azure AD token validation (middleware)
   - RBAC: Admin, Legal, Product, Security, Auditor, Viewer

3. **RAG Chat**:
   - Vector retrieval from signal_vectors
   - Context building (top-5 signals)
   - LLM QA with citations

4. **Frontend** (Next.js — Phase 3):
   - Login via Azure AD
   - Company profile form
   - Dashboard with signals & tasks
   - Signal detail + LLM outputs
   - RAG chat widget

## 📦 Project Structure

```
IRPRO/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── core/
│   │   │   ├── __init__.py
│   │   │   └── config.py
│   │   ├── db/
│   │   │   ├── __init__.py
│   │   │   ├── db.py (connection, sessions, migrations)
│   │   │   ├── models.py (SQLAlchemy ORM)
│   │   │   └── migrations/
│   │   │       └── 001_init_schema.sql
│   │   ├── ingest/
│   │   │   ├── __init__.py
│   │   │   ├── __main__.py (entry point)
│   │   │   ├── feed_fetcher.py (RSS/JSON parsing)
│   │   │   ├── scheduler.py (ingestion loop)
│   │   │   └── queue_publisher.py (Service Bus)
│   │   └── processor/
│   │       ├── __init__.py
│   │       ├── __main__.py (entry point)
│   │       ├── llm_client.py (Azure OpenAI)
│   │       ├── impact_mapper.py (hybrid matching)
│   │       └── worker.py (queue consumer)
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .env.example
├── tests/
│   ├── __init__.py
│   └── test_backend.py
├── infra/
│   ├── postgres_setup.sql (migrations)
│   ├── bicep/ (Azure IaC templates — future)
│   └── docker-compose.override.yml (local overrides — future)
├── prompts/
│   └── templates.json (LLM prompt templates)
├── docker-compose.yml (local dev stack)
├── setup.sh (local setup script)
└── README.md (docs)
```

## ✨ Highlights

- ✅ **Fully functional** ingestion + processing pipeline
- ✅ **Multi-tenant** design with RLS
- ✅ **Production-ready** SQL migrations & models
- ✅ **Mock modes** for local dev (no Azure credentials needed)
- ✅ **Deterministic** LLM outputs (repeatable, testable)
- ✅ **Hybrid matching** with explainability
- ✅ **Audit trail** (signal_history, llm_metadata)
- ✅ **Containerized** (Dockerfile, Docker Compose)
- ✅ **Tested** (8 unit tests, pytest)
- ✅ **Documented** (700+ line README)

---

**Ready to implement FastAPI backend & Next.js frontend!**
