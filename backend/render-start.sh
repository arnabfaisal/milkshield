#!/bin/sh
# Render start command (free plan has no shell or pre-deploy step):
# derive driver URLs, migrate, seed idempotently, register Google operators, serve.
set -e

if [ -n "$RENDER_DB_URL" ]; then
  base="${RENDER_DB_URL#postgres://}"
  base="${base#postgresql://}"
  export DATABASE_URL="postgresql+asyncpg://${base}"
  export SYNC_DATABASE_URL="postgresql+psycopg://${base}"
fi

alembic upgrade head
python -m app.db.seed_unions

# Demo accounts get the secret DEV_SEED_PASSWORD from the Render dashboard, never a default.
if [ -n "$DEV_SEED_PASSWORD" ]; then
  python -c "import asyncio, os; from app.db.seed_users import seed_dev_users; print('seeded', asyncio.run(seed_dev_users(password=os.environ['DEV_SEED_PASSWORD'])), 'demo users')"
fi

# GOOGLE_OPERATORS="you@gmail.com=feedmill@milkshield.bd,other@gmail.com=processor@milkshield.bd"
if [ -n "$GOOGLE_OPERATORS" ]; then
  for pair in $(echo "$GOOGLE_OPERATORS" | tr ',' ' '); do
    python -m app.db.register_google_operator --email "${pair%%=*}" --like "${pair#*=}"
  done
fi

exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
