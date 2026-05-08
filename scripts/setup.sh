#!/bin/bash
set -e

echo "======================================"
echo "  XAUUSD Trading Platform Setup"
echo "======================================"

# 1. Check dependencies
command -v docker &>/dev/null || { echo "Docker required"; exit 1; }
command -v docker-compose &>/dev/null || { echo "docker-compose required"; exit 1; }

# 2. Create .env from example
if [ ! -f .env ]; then
    cp .env.example .env
    echo ".env created from .env.example"
    echo "IMPORTANT: Edit .env and add your API keys before starting!"
fi

# 3. Create necessary directories
mkdir -p backend/logs backend/models

# 4. Start infrastructure only (DB + Redis)
echo "Starting database and cache..."
docker-compose up -d postgres redis

# 5. Wait for Postgres
echo "Waiting for PostgreSQL..."
until docker-compose exec -T postgres pg_isready -U xauusd 2>/dev/null; do
    sleep 2
done
echo "PostgreSQL ready"

# 6. Run migrations
echo "Running database migrations..."
docker-compose run --rm backend alembic upgrade head 2>/dev/null || \
    docker-compose run --rm backend python -c "
import asyncio
from app.db.base import engine, Base
from app.models import *
async def create():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
asyncio.run(create())
"

echo ""
echo "======================================"
echo "  Setup complete!"
echo "======================================"
echo ""
echo "Next steps:"
echo "  1. Edit .env with your API keys"
echo "  2. Run: docker-compose up -d"
echo "  3. Open: http://localhost:3000"
echo "  4. API Docs: http://localhost:8000/docs"
echo ""
echo "WITHOUT API KEYS: The platform runs in"
echo "synthetic demo mode (not for live trading)"
