# IRPRO — Enterprise Regulatory Impact Platform

Backend implementation for MVP: ingestion, processing, and database layer.

## Quick Start

### Prerequisites

- Python 3.11+
- PostgreSQL 14+ (with pgvector extension)
- Docker & Docker Compose (for local Postgres)

### 1. Local Setup

```bash
cd backend
bash ../setup.sh
source venv/bin/activate
```

### 2. Start PostgreSQL (local dev)

```bash
docker-compose up -d postgres pgadmin
```

Verify with:
```bash
psql -U postgres -h localhost -d irpro
```

### 3. Set Environment Variables

```bash
cp .env.example .env
# Edit .env with your Azure credentials (optional for mock mode)
```

### 4. Run Ingestion Service

```bash
# Terminal 1: Start ingestion scheduler (fetches feeds hourly)
python -m app.ingest
```

Logs:
```
INFO: Starting ingestion loop (interval=3600s)
INFO: Running ingestion for tenant ...
INFO: Created new raw_doc: ...
```

### 5. Run Processing Worker

```bash
# Terminal 2: Start processing worker (classifies signals, generates embeddings)
python -m app.processor
```

Logs:
```
INFO: Starting processing worker loop (check_interval=30s)
INFO: Processing 1 messages from queue
INFO: Classified as: domain=ai, severity=7
```

## Architecture

```
Ingestion Service                Processing Worker              Database
├─ Fetch RSS/JSON feeds    ─→    ├─ Consume queue             ┌─ raw_docs
├─ Parse items            ─→    ├─ LLM classify/extract      ├─ signals
├─ Compute hash           ─→    ├─ Generate embeddings       ├─ signal_vectors
├─ Upsert raw_docs        ─→    ├─ Impact mapping            ├─ companies
└─ Enqueue new/changed    ─→    ├─ Generate tasks            └─ tasks
                                 └─ Store audit trail
```

## Key Files

### Database

- `app/db/models.py` — SQLAlchemy ORM models (Tenant, Source, RawDoc, Signal, Company, Task, etc.)
- `app/db/__init__.py` — Connection pooling & session management
- `app/db/migrations/001_init_schema.sql` — Initial schema with pgvector

### Ingestion

- `app/ingest/feed_fetcher.py` — RSS/JSON feed parsing & raw doc upsert
- `app/ingest/scheduler.py` — Scheduled ingestion loop
- `app/ingest/__main__.py` — Entry point for ingestion service
- `app/ingest/queue_publisher.py` — Azure Service Bus integration

### Processing

- `app/processor/llm_client.py` — Azure OpenAI wrapper (classification, embeddings, tasks)
- `app/processor/impact_mapper.py` — Hybrid vector + deterministic matching
- `app/processor/worker.py` — Queue consumer & signal processor
- `app/processor/__main__.py` — Entry point for worker service

### Configuration

- `app/core/config.py` — Settings from environment
- `.env.example` — Environment variables template
- `requirements.txt` — Python dependencies
- `Dockerfile` — Container build

## Environment Variables

```
DATABASE_URL                   PostgreSQL connection string
AZURE_OPENAI_ENDPOINT         Azure OpenAI endpoint (optional)
AZURE_OPENAI_API_KEY          Azure OpenAI API key (optional)
SERVICE_BUS_CONNECTION_STRING  Azure Service Bus (optional)
DEBUG                          Debug mode (true/false)
LOG_LEVEL                      Logging level (DEBUG, INFO, WARNING, ERROR)
```

If Azure services are not configured, the system uses mock responses for development.

## Testing

```bash
# Run unit tests
pytest tests/test_backend.py -v

# Run with coverage
pytest tests/test_backend.py --cov=app
```

## Development Features

### Mock LLM Responses

When `AZURE_OPENAI_API_KEY` is not set, the system generates mock responses:
- Classification returns `domain=ai`, `severity=7`, etc.
- Embeddings are deterministically hashed (repeatable for same input)

### Mock Service Bus

When `SERVICE_BUS_CONNECTION_STRING` is not set, messages are logged but not actually queued.

### Local Testing Workflow

1. **Setup Postgres**: `docker-compose up postgres`
2. **Start ingestion**: `python -m app.ingest` (will create sample sources or use existing)
3. **Start worker**: `python -m app.processor`
4. **Trigger ingestion** (optional, for testing):
   ```python
   from app.db import SessionLocal
   from app.ingest.scheduler import run_ingestion_for_tenant
   from app.db.models import Tenant
   
   db = SessionLocal()
   tenant = db.query(Tenant).first()
   if tenant:
       run_ingestion_for_tenant(str(tenant.id))
   ```

## Adding Data Sources

To add a feed source:

```python
from app.db import SessionLocal
from app.db.models import Tenant, Source

db = SessionLocal()
tenant = db.query(Tenant).first()

# Federal Register API (USA)
source = Source(
    tenant_id=tenant.id,
    name="Federal Register — AI Executive Order",
    url="https://www.federalregister.gov/documents/search?agencies[]=executive-office-of-the-president&conditions%5Bterm%5D=ai&format=json",
    country="US",
    domain="ai",
    format="json"
)
db.add(source)
db.commit()
```

### Supported Feed Formats

- **RSS/XML**: Standard RSS 2.0 with `<item>`, `<title>`, `<description>`, `<link>`, `<guid>`, `<pubDate>`
- **JSON**: Custom format `{"items": [{guid, title, link, pubdate, description}, ...]}`

## Database Schema Highlights

### Tenant Isolation

All data is scoped to `tenant_id`. RLS policies enforce this:
```sql
SELECT * FROM signals WHERE tenant_id = current_setting('app.tenant_id')::uuid;
```

### Vector Search

Signal and company embeddings are stored in pgvector columns:
```sql
SELECT s.id, 1 - (sv.embedding <#> qv.embedding) AS similarity
FROM signal_vectors sv
JOIN signals s ON s.id = sv.signal_id
WHERE tenant_id = '<tenant_id>'
ORDER BY sv.embedding <#> qv.embedding
LIMIT 10;
```

### Impact Mapping

Tasks are auto-generated based on:
- Vector similarity (cosine): 60% weight
- Country match: 25% weight
- Product overlap: 15% weight

Threshold for task creation: `score >= 0.60`

## Scaling Considerations

### Ingestion

- Run one ingestion service per cluster (stateless, but coordinates source fetching)
- Parallelization: use Azure Container Apps with KEDA autoscaling on queue depth
- Rate limiting: respect feed rate limits (add backoff per source)

### Processing

- Run multiple worker instances
- Scale horizontally via Service Bus queue depth
- DLQ for failed messages (configurable retry policy)

### Database

- Use read replicas for RAG retrieval queries
- Tune `ivfflat` index `lists` parameter based on dataset size
- Monitor connection pool saturation

## Observability

### Logging

- Structured logs to stdout (compatible with Azure Monitor)
- Log levels: DEBUG (full), INFO (events), WARNING (issues), ERROR (failures)

### Metrics to Instrument

- Ingestion cycle duration & success rate
- Queue depth & processing latency
- LLM call count, cost, and latency
- Vector index query performance
- Task generation rate

### Health Checks

```bash
# Check Postgres
psql -U postgres -h localhost -d irpro -c "SELECT 1"

# Check ingestion loop is running
ps aux | grep "python -m app.ingest"

# Check worker loop is running
ps aux | grep "python -m app.processor"
```

## Production Checklist

- [ ] Set up real Azure OpenAI account and endpoints
- [ ] Configure Azure Service Bus connection string
- [ ] Enable database encryption at rest
- [ ] Set up Private Link for Postgres (VNet only)
- [ ] Configure Managed Identity for Azure auth
- [ ] Set up Application Insights for monitoring
- [ ] Enable RLS policies in Postgres
- [ ] Configure audit logging (signal_history)
- [ ] Set up CI/CD (GitHub Actions → ACR → Container Apps)
- [ ] Define SLOs and alerts
- [ ] Add rate limiting & quotas per tenant
- [ ] Enable API authentication (next phase)

## Next Steps

1. **FastAPI Backend** — REST endpoints for companies, signals, tasks, RAG chat
2. **Next.js Frontend** — Dashboard, profile form, signal detail, RAG chat widget
3. **Integrations** — Jira, ServiceNow, Teams/Slack connectors
4. **Performance Tuning** — Batch embeddings, prompt caching, vector index optimization

## Troubleshooting

### "psycopg.OperationalError: connection failed"

Postgres not running:
```bash
docker-compose up postgres
```

### "ImportError: No module named azure.ai.openai"

Install Azure SDK:
```bash
pip install azure-ai-openai
```

### No messages being processed

Check Service Bus is configured and messages are being enqueued. In dev mode, messages are logged but not actually queued.

### Vector index slow

Rebuild the index:
```sql
REINDEX INDEX idx_signal_vectors_embedding;
```

## Support

For issues, check:
- Database migrations applied: `\dt` in psql
- Source configuration: `SELECT * FROM sources WHERE is_active = true`
- Tenant setup: `SELECT * FROM tenants`
- Worker logs for LLM/embedding errors
- Queue depth: `SELECT COUNT(*) FROM [Service Bus queue]`

---

**IRPRO Backend** — Ready for enterprise deployment on Azure Container Apps + Postgres + pgvector.
