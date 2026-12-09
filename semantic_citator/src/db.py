import os
from contextlib import asynccontextmanager

try:
    from psycopg_pool import AsyncConnectionPool
except ImportError:
    AsyncConnectionPool = None

POSTGRES_URI = os.getenv(
    "DATABASE_URL", 
    "postgres://postgres:postgres@localhost:5432/semantic_citator"
)

@asynccontextmanager
async def get_postgres_pool():
    if AsyncConnectionPool is None:
        raise RuntimeError("psycopg_pool is required to open a Postgres connection pool.")
    async with AsyncConnectionPool(
        conninfo=POSTGRES_URI,
        max_size=20,
        kwargs={"autocommit": True, "prepare_threshold": 0}
    ) as pool:
        yield pool
