#!/bin/bash
# Local development setup script

set -e

echo "🔧 IRPRO Backend — Local Setup"

# Check Python version
PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
echo "✓ Python $PYTHON_VERSION"

# Create venv if not exists
if [ ! -d "venv" ]; then
    echo "📦 Creating virtual environment..."
    python3 -m venv venv
fi

# Activate venv
source venv/bin/activate
echo "✓ Virtual environment activated"

# Install dependencies
echo "📚 Installing dependencies..."
pip install -q -r requirements.txt
echo "✓ Dependencies installed"

# Setup .env
if [ ! -f backend/.env ]; then
    echo "⚙️ Creating .env from template..."
    cp backend/.env.example backend/.env
    echo "✓ .env created (edit with your Azure credentials if using real services)"
fi

echo ""
echo "✅ Setup complete!"
echo ""
echo "Next steps:"
echo "1. Start PostgreSQL with pgvector (see docker-compose.yml)"
echo "2. Run migrations: python -m app.db"
echo "3. In one terminal: python -m app.ingest  # Ingestion scheduler"
echo "4. In another terminal: python -m app.processor  # Processing worker"
