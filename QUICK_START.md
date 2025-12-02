# Quick Start Guide — IRPRO Backend

## What's Been Built

✅ **Ingestion Service** — Fetches RSS/JSON feeds hourly, deduplicates, enqueues new docs  
✅ **Processing Worker** — Consumes queue, classifies signals via LLM, generates embeddings, maps impact, creates tasks  
✅ **Database Schema** — 10 tables with pgvector, RLS for multi-tenancy, audit trail  
✅ **Configuration** — Settings, mock modes for local dev, environment variables  
✅ **Containerization** — Dockerfile, Docker Compose for local Postgres + pgAdmin  
✅ **Testing** — Unit tests with pytest  
✅ **Documentation** — README + comprehensive implementation summary  

---

## 60-Second Local Setup

### 1. Clone & Install Dependencies

```bash
cd /Users/harichandraprasad/IRPRO
python3 -m venv venv
source venv/bin/activate
pip install -r backend/requirements.txt
```

### 2. Start Postgres (Docker)

```bash
docker-compose up -d postgres pgadmin
# Wait 5 seconds for Postgres to be ready
```

### 3. Create .env File

```bash
cd backend
cp .env.example .env
# Leave defaults for mock mode (no Azure credentials needed)
```

### 4. Start Ingestion Service (Terminal 1)

```bash
cd /Users/harichandraprasad/IRPRO/backend
source ../venv/bin/activate
python -m app.ingest
```

**Expected output:**
```
INFO: Starting ingestion loop (interval=3600s)
INFO: Running ingestion for 1 tenants
```

### 5. Start Processing Worker (Terminal 2)

```bash
cd /Users/harichandraprasad/IRPRO/backend
source ../venv/bin/activate
python -m app.processor
```

**Expected output:**
```
INFO: Starting processing worker loop (check_interval=30s)
INFO: Processing 0 messages from queue
```

---

## Test the Pipeline

### Create Sample Tenant & Source

```bash
python3 << 'EOF'
from app.db.db import SessionLocal
from app.db.models import Tenant, Source
from uuid import uuid4

db = SessionLocal()

# Create tenant
tenant = Tenant(name="Test Corp", plan="starter")
db.add(tenant)
db.commit()
print(f"✓ Created tenant: {tenant.id}")

# Create sample source (Federal Register mock)
source = Source(
    tenant_id=tenant.id,
    name="Federal Register (Mock)",
    url="https://www.federalregister.gov/documents/search?agencies[]=executive-office-of-the-president&format=json",
    country="US",
    domain="ai",
    format="json"
)
db.add(source)
db.commit()
print(f"✓ Created source: {source.id}")

db.close()
EOF
```

### Trigger Ingestion

```bash
python3 << 'EOF'
from app.db.db import SessionLocal
from app.ingest.scheduler import run_ingestion_for_tenant
from app.db.models import Tenant

db = SessionLocal()
tenant = db.query(Tenant).first()
if tenant:
    count = run_ingestion_for_tenant(str(tenant.id))
    print(f"✓ Ingestion complete: {count} documents found")
else:
    print("❌ No tenants found")
db.close()
EOF
```

### Check Database

```bash
psql -U postgres -h localhost -d irpro << 'EOF'
SELECT COUNT(*) as raw_doc_count FROM raw_docs;
SELECT COUNT(*) as signal_count FROM signals;
SELECT COUNT(*) as task_count FROM tasks;
EOF
```

---

## File Structure

```
/Users/harichandraprasad/IRPRO/
├── backend/
│   ├── app/
│   │   ├── ingest/        ← Feed fetching & scheduling
│   │   ├── processor/      ← LLM classification & task generation
│   │   ├── db/             ← Database models & migrations
│   │   └── core/           ← Configuration
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .env.example
├── tests/
│   └── test_backend.py
├── prompts/
│   └── templates.json
├── docker-compose.yml
├── README.md
└── IMPLEMENTATION_SUMMARY.md
```

---

## Key Commands

| Task | Command |
|------|---------|
| Start local Postgres | `docker-compose up -d postgres` |
| Stop Postgres | `docker-compose down` |
| View Postgres logs | `docker-compose logs postgres` |
| Connect to Postgres | `psql -U postgres -h localhost -d irpro` |
| Access pgAdmin | http://localhost:5050 (admin/admin) |
| Run tests | `pytest tests/test_backend.py -v` |
| Run ingestion service | `python -m app.ingest` |
| Run processing worker | `python -m app.processor` |
| Build Docker image | `docker build -t irpro-backend:latest backend/` |

---

## Architecture

```
Ingestion (hourly) → Raw Docs → Queue → Processor → Signals → Impact Map → Tasks
                   ↓            ↓               ↓         ↓
                 Postgres      Postgres     Postgres   Postgres
                                            (pgvector)
```

---

## What You Can Now Do

1. ✅ **Fetch & parse feeds** — RSS/JSON formats supported
2. ✅ **Deduplicate documents** — Content hash prevents reprocessing
3. ✅ **Classify with LLM** — Domain, severity, deadlines, impacted assets
4. ✅ **Generate embeddings** — 1536-dim vectors for signals & companies
5. ✅ **Map exposures** — Vector + deterministic matching (vector 60%, country 25%, product 15%)
6. ✅ **Auto-generate tasks** — With suggested actions & team assignments
7. ✅ **Audit everything** — Signal history, llm_metadata, timestamps

---

## Next: FastAPI Backend

To add REST API endpoints (companies, signals, tasks, RAG chat), create:

- `backend/app/api/` → FastAPI routes
- Authentication middleware (Azure AD)
- RAG chat endpoint with vector search

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| "psycopg.OperationalError: connection refused" | `docker-compose up postgres` |
| "ImportError: No module named 'app'" | Run from `backend/` directory |
| No migrations applied | Check Postgres is running, logs show "✓ 001_init_schema.sql" |
| Worker not processing messages | Check Service Bus is mocked (should be in logs); manually trigger ingestion |
| Slow queries | Rebuild vector index: `REINDEX INDEX idx_signal_vectors_embedding;` |

---

## Production Checklist

- [ ] Configure Azure OpenAI endpoint & key
- [ ] Set up Azure Service Bus connection string
- [ ] Enable RLS policies in Postgres (RLS policies already in migrations)
- [ ] Set up Private Link for Postgres
- [ ] Configure Managed Identity for Azure auth
- [ ] Deploy as Container Apps (auto-scaling enabled)
- [ ] Set up Application Insights monitoring
- [ ] Enable encryption at rest (Postgres managed service)
- [ ] Add API authentication (phase 2)
- [ ] Define backup/retention policies

---

## Support

Check logs:
```bash
# Ingestion logs
docker-compose logs postgres | grep ERROR

# Database queries
psql -U postgres -h localhost -d irpro -c "SELECT COUNT(*) FROM raw_docs;"

# Vector search test
psql -U postgres -h localhost -d irpro << 'EOF'
SELECT id, embedding <-> '[0.1, 0.2, ...]'::vector(1536) AS distance
FROM signal_vectors LIMIT 5;
EOF
```

---

**🚀 Backend ready! Next: FastAPI + Next.js frontend**
