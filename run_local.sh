#!/bin/bash
# IRPRO Local Automation Script
set -e

echo "\n🚀 IRPRO: Automated Local Deployment\n"

# 1. Start Postgres (if not running)
echo "🔄 Starting PostgreSQL (docker-compose)..."
docker-compose up -d postgres
sleep 5

# 2. Python venv & dependencies
if [ ! -d "venv" ]; then
    echo "📦 Creating Python venv..."
    python3 -m venv venv
fi
source venv/bin/activate
pip install -r backend/requirements.txt

# 3. Environment setup
if [ ! -f backend/.env ]; then
    cp backend/.env.example backend/.env
    echo "⚙️ .env created (edit for Azure if needed)"
fi

# 4. Apply migrations (auto-applied by services, but run explicitly)
echo "🗄️ Applying DB migrations..."
python -m app.db || true

# 5. Create sample tenant & source
python3 << 'EOF'
from app.db.db import SessionLocal
from app.db.models import Tenant, Source

db = SessionLocal()
if not db.query(Tenant).first():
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
EOF

# 6. Start ingestion (background)
echo "🟢 Starting ingestion service..."
nohup python -m app.ingest > logs/ingest.log 2>&1 &

# 7. Start processing worker (background)
echo "🟢 Starting processing worker..."
nohup python -m app.processor > logs/worker.log 2>&1 &

# 8. Show status
echo "\n✅ IRPRO backend is running!"
echo "- Ingestion: tail -f logs/ingest.log"
echo "- Worker:   tail -f logs/worker.log"
echo "- DB:       docker-compose exec postgres psql -U postgres -d irpro"
