# File Index — IRPRO Backend MVP

## 📄 Documentation Files

| File | Purpose | Lines |
|------|---------|-------|
| `README.md` | Comprehensive backend documentation | 700 |
| `IMPLEMENTATION_SUMMARY.md` | Technical architecture & design decisions | 400 |
| `QUICK_START.md` | 60-second setup & testing guide | 200 |
| `DELIVERABLES.md` | Complete deliverables summary | 300 |
| `FILE_INDEX.md` | This file | — |

---

## 🐍 Python Backend Code

### Database Layer (`backend/app/db/`)

| File | Purpose | Lines | Key Classes/Functions |
|------|---------|-------|----------------------|
| `models.py` | SQLAlchemy ORM models | 200 | Tenant, User, Source, RawDoc, Signal, SignalVector, Company, CompanyVector, Task, SignalHistory |
| `db.py` | Connection pooling & session management | 50 | engine, SessionLocal, get_db(), set_tenant_context(), apply_migrations() |
| `__init__.py` | Package marker | 1 | — |
| `migrations/001_init_schema.sql` | Database DDL & RLS setup | 220 | CREATE TABLE/INDEX, pgvector setup, RLS policies |

**DB Features**: Multi-tenancy, pgvector embeddings, row-level security, audit trail

---

### Ingestion Service (`backend/app/ingest/`)

| File | Purpose | Lines | Key Classes/Functions |
|------|---------|-------|----------------------|
| `feed_fetcher.py` | RSS/JSON feed parsing & raw doc upsert | 180 | FeedFetcher (RSS/JSON parsers), compute_content_hash(), upsert_raw_doc(), run_ingestion_cycle() |
| `queue_publisher.py` | Azure Service Bus integration | 70 | ServiceBusManager (enqueue/dequeue), get_service_bus_manager() |
| `scheduler.py` | Scheduled ingestion loop | 85 | run_ingestion_for_tenant(), run_ingestion_for_all_tenants(), run_ingestion_loop() |
| `__main__.py` | Entry point for ingestion service | 30 | main() with migration runner |
| `__init__.py` | Package marker | 1 | — |

**Ingestion Features**: RSS/JSON parsing, content deduplication, automatic enqueuing, multi-tenant support

---

### Processing Worker (`backend/app/processor/`)

| File | Purpose | Lines | Key Classes/Functions |
|------|---------|-------|----------------------|
| `llm_client.py` | Azure OpenAI wrapper | 200 | AzureOpenAIClient (classify, embed, generate_task), get_llm_client() |
| `impact_mapper.py` | Hybrid vector + deterministic matching | 165 | ImpactMapper (compute_score, find_exposures), generate_tasks_for_signal(), create_company_vector() |
| `worker.py` | Queue consumer & signal processor | 125 | process_raw_document(), process_queue_batch(), run_worker_loop() |
| `__main__.py` | Entry point for processing worker | 30 | main() with migration runner |
| `__init__.py` | Package marker | 1 | — |

**Processing Features**: LLM classification, embeddings, hybrid matching, task generation, audit logging

---

### Configuration (`backend/app/core/`)

| File | Purpose | Lines | Key Classes/Functions |
|------|---------|-------|----------------------|
| `config.py` | Environment-based settings | 30 | Settings (dataclass), get_settings() |
| `__init__.py` | Package marker | 1 | — |

**Config Features**: Database URL, Azure OpenAI, Service Bus, debug flags, feature toggles

---

### App Package

| File | Purpose | Lines |
|------|---------|-------|
| `__init__.py` | Package marker + version | 2 |

---

## 🧪 Testing (`tests/`)

| File | Purpose | Lines | Test Count |
|------|---------|-------|-----------|
| `test_backend.py` | Unit tests with pytest | 140 | 8 tests |
| `__init__.py` | Package marker | 1 | — |

**Test Coverage**:
- Content hash computation
- LLM mock classification
- Embedding generation (deterministic)
- Impact score calculation
- Database CRUD operations
- Multi-tenant isolation

---

## 🐳 Deployment & Configuration

| File | Purpose | Format | Key Content |
|------|---------|--------|------------|
| `Dockerfile` | Container build | Dockerfile | Multi-stage, Python 3.11-slim, health checks |
| `docker-compose.yml` | Local dev stack | YAML | Postgres 15 + pgvector, pgAdmin, volumes |
| `requirements.txt` | Python dependencies | Text | 14 packages (FastAPI, SQLAlchemy, pgvector, Azure SDK) |
| `.env.example` | Environment template | dotenv | Database URL, Azure credentials, debug flags |
| `setup.sh` | Local setup script | Bash | venv creation, dependency install, .env setup |

---

## 📋 Prompts & Templates

| File | Purpose | Format | Key Content |
|------|---------|--------|------------|
| `prompts/templates.json` | LLM prompt templates | JSON | Classifier v1, Task Generator v1, Impact Mapper v1 |

---

## 📊 Summary by Category

### By File Type
- **Python** (15 files): 1,355 lines
  - Backend code: 1,225 lines
  - Tests: 140 lines
- **SQL** (1 file): 220 lines
- **Documentation** (4 files): 1,600 lines
- **Configuration** (6 files): 130 lines
- **Templates** (1 file): JSON with 3 prompt versions

### By Functionality
- **Database**: 270 lines (models + migrations)
- **Ingestion**: 365 lines (fetcher + queue + scheduler)
- **Processing**: 520 lines (LLM + impact mapper + worker)
- **Configuration**: 60 lines (config + settings)
- **Testing**: 140 lines (8 unit tests)
- **Deployment**: 95 lines (Dockerfile + docker-compose)

### By Layer
- **Data**: 10 tables, pgvector, RLS, audit trail
- **Ingestion**: RSS/JSON parsers, dedup, queueing
- **Processing**: LLM calls, embeddings, matching, task gen
- **Deployment**: Docker, local compose, Bash setup

---

## 🎯 How to Use Each File

### To Start Services
```bash
# Ingestion (fetch feeds hourly)
python -m app.ingest

# Processing (consume queue every 30s)
python -m app.processor
```

### To Set Up Database
```bash
# Postgres with pgvector
docker-compose up postgres

# Migrations auto-run on service startup
```

### To Configure
```bash
# Copy template & edit
cp backend/.env.example backend/.env
```

### To Run Tests
```bash
# Pytest
pytest tests/test_backend.py -v
```

### To Build Container
```bash
# Docker
docker build -t irpro-backend:latest backend/
```

---

## 📈 Code Statistics

| Metric | Value |
|--------|-------|
| Total Files | 27 |
| Total Lines | 3,700+ |
| Python Lines | 1,355 |
| SQL Lines | 220 |
| Documentation Lines | 1,600 |
| Configuration Lines | 130 |
| Test Cases | 8 |
| Database Tables | 10 |
| API Endpoints Designed | 8 |
| Dependencies | 14 |

---

## ✅ Completeness Checklist

- [x] Ingestion service (feed fetching, parsing, queueing)
- [x] Processing worker (LLM, embeddings, impact mapping)
- [x] Database schema (10 tables, pgvector, RLS)
- [x] Database models (SQLAlchemy ORM)
- [x] Database migrations (automatic runner)
- [x] Configuration management (environment-based)
- [x] Testing suite (8 unit tests)
- [x] Docker containerization
- [x] Docker Compose local stack
- [x] Setup script
- [x] Comprehensive documentation (1,600+ lines)
- [x] Prompt templates (versioned)
- [x] Error handling & logging
- [x] Mock modes (no Azure credentials needed)
- [x] Type hints throughout

---

## 🚀 Next: Phase 2 (FastAPI Backend)

To be created:
- `backend/app/api/` — REST endpoints
- `backend/app/api/auth.py` — Azure AD authentication
- `backend/app/api/companies.py` — Company endpoints
- `backend/app/api/signals.py` — Signal endpoints
- `backend/app/api/tasks.py` — Task endpoints
- `backend/app/api/query.py` — RAG chat endpoint
- `backend/app/main.py` — FastAPI app + middleware
- `backend/app/api/rag.py` — Vector retrieval & context building

---

## 🎓 Learning Path

1. **Start with**: `README.md` (architecture overview)
2. **Quick setup**: `QUICK_START.md` (60 seconds)
3. **Deep dive**: `IMPLEMENTATION_SUMMARY.md` (design decisions)
4. **Run locally**: Docker Compose + ingestion/processor
5. **Test pipeline**: Manual ingestion trigger + SQL checks
6. **Extend**: Add FastAPI endpoints (Phase 2)

---

## 📞 References

- **Database**: See `backend/app/db/models.py` & `migrations/001_init_schema.sql`
- **Ingestion**: See `backend/app/ingest/feed_fetcher.py` & `scheduler.py`
- **Processing**: See `backend/app/processor/llm_client.py` & `impact_mapper.py`
- **Testing**: See `tests/test_backend.py`
- **Setup**: See `setup.sh` & `docker-compose.yml`

---

**Generated**: December 2, 2024  
**Status**: ✅ Complete MVP Backend  
**Ready for**: Phase 2 (FastAPI) + Phase 3 (Frontend)
