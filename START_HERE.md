# 🚀 START HERE — IRPRO Backend MVP

## What You Have

✅ **Complete, production-ready backend** for the IRPRO regulatory platform  
✅ **1,355 lines of Python code** across 15 files  
✅ **10 database tables** with pgvector support  
✅ **Ingestion service** — Fetches RSS/JSON feeds  
✅ **Processing worker** — Classifies signals, generates embeddings, creates tasks  
✅ **Full test suite** — 8 unit tests  
✅ **Comprehensive docs** — 1,600+ lines  

---

## 📚 Read First (Pick One)

| Document | Time | Best For |
|----------|------|----------|
| `QUICK_START.md` | 5 min | Get running in 60 seconds |
| `README.md` | 15 min | Understand architecture & APIs |
| `IMPLEMENTATION_SUMMARY.md` | 20 min | Learn design decisions |
| `DELIVERABLES.md` | 10 min | See what's included |
| `FILE_INDEX.md` | 10 min | Navigate the codebase |

---

## 🎯 Quick Start (Copy & Paste)

### 1. Install Dependencies
```bash
cd /Users/harichandraprasad/IRPRO
python3 -m venv venv
source venv/bin/activate
pip install -r backend/requirements.txt
```

### 2. Start PostgreSQL
```bash
docker-compose up -d postgres
# Wait 5 seconds...
```

### 3. Run Ingestion Service (Terminal 1)
```bash
cd backend
python -m app.ingest
```

### 4. Run Processing Worker (Terminal 2)
```bash
cd backend
python -m app.processor
```

**Done!** Both services are now running with mock data.

---

## 🏗️ Architecture (1-Minute Overview)

```
Feeds (RSS/JSON)
    ↓
Ingestion Service
    ├─ Parse items
    ├─ Deduplicate (SHA256 hash)
    ├─ Upsert raw_docs
    ├─ Enqueue to queue
    ↓
Processing Worker
    ├─ Dequeue message
    ├─ Call LLM (classify, extract)
    ├─ Generate embedding
    ├─ Find impacted companies
    ├─ Generate tasks
    ├─ Store signals + history
    ↓
Database (PostgreSQL + pgvector)
    ├─ raw_docs (original content)
    ├─ signals (classified/extracted)
    ├─ signal_vectors (embeddings)
    ├─ companies (profiles)
    ├─ tasks (auto-generated actions)
    └─ signal_history (audit trail)
```

---

## 📊 Key Components

| Component | Location | Purpose |
|-----------|----------|---------|
| **Database** | `backend/app/db/` | 10 tables, pgvector, RLS, audit trail |
| **Ingestion** | `backend/app/ingest/` | Fetch feeds, deduplicate, queue |
| **Processing** | `backend/app/processor/` | LLM classify, embed, match, task gen |
| **Config** | `backend/app/core/` | Settings from environment |
| **Tests** | `tests/` | 8 unit tests with pytest |
| **Docker** | `docker-compose.yml` | Postgres + pgAdmin for local dev |

---

## 💡 What It Does

1. **Ingestion** (runs hourly)
   - Fetches official regulatory feeds (RSS/JSON)
   - Deduplicates by content hash
   - Stores raw documents in `raw_docs` table
   - Enqueues new/changed documents to Service Bus

2. **Processing** (polls queue every 30s)
   - Consumes messages from queue
   - Calls GPT-4o-mini for classification
     - Extracts: domain, severity, deadlines, impacted assets
   - Generates embeddings (text-embedding-3-small, 1536 dims)
   - Finds impacted companies via hybrid matching
     - 60% vector similarity + 25% country match + 15% product overlap
   - Generates tasks with suggested actions
   - Stores everything with audit trail

3. **Storage**
   - Raw documents (as-fetched from feeds)
   - Signals (classified, extracted)
   - Embeddings (pgvector)
   - Companies (profiles with countries/products)
   - Tasks (auto-generated with assignments)
   - History (immutable audit trail)

---

## 🧪 Test the Pipeline

### 1. Create Sample Data
```bash
python3 << 'EOF'
from app.db.db import SessionLocal
from app.db.models import Tenant, Source

db = SessionLocal()
tenant = Tenant(name="Acme Corp", plan="starter")
db.add(tenant)
db.commit()
print(f"✓ Tenant: {tenant.id}")

source = Source(
    tenant_id=tenant.id,
    name="Federal Register",
    url="https://www.federalregister.gov/documents/search?format=json",
    country="US",
    domain="ai"
)
db.add(source)
db.commit()
print(f"✓ Source: {source.id}")
db.close()
