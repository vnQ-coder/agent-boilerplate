"""
PostgreSQL Skill — production-ready async PostgreSQL operations.

Uses asyncpg for maximum performance (3x faster than psycopg2).
Uses Drizzle ORM for TypeScript projects (see /frameworks/mastra/agent.ts).
No mocks. Real connections. Connection pooling configured.

Requires: pip install asyncpg psycopg2-binary
"""
import os
from typing import Any
from datetime import datetime, timezone
from contextlib import asynccontextmanager
from dotenv import load_dotenv

load_dotenv()

# ── Connection Pool (singleton) ───────────────────────────────────────────────
_pool = None


async def get_pool():
    """Get or create the asyncpg connection pool."""
    global _pool
    if _pool is None:
        import asyncpg
        _pool = await asyncpg.create_pool(
            dsn=os.environ["DATABASE_URL"],
            min_size=5,
            max_size=20,
            command_timeout=30,
            max_inactive_connection_lifetime=300,
            statement_cache_size=100,
        )
    return _pool


async def close_pool():
    """Close the connection pool on shutdown."""
    global _pool
    if _pool:
        await _pool.close()
        _pool = None


@asynccontextmanager
async def get_connection():
    """Context manager for a single connection from the pool."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        yield conn


# ── Query Execution ───────────────────────────────────────────────────────────
async def fetchone(query: str, *args) -> dict | None:
    """
    Fetch a single row. Returns None if not found.

    Usage:
        user = await fetchone("SELECT * FROM users WHERE id = $1", user_id)
    """
    async with get_connection() as conn:
        row = await conn.fetchrow(query, *args)
        return dict(row) if row else None


async def fetchall(query: str, *args) -> list[dict]:
    """
    Fetch all rows matching the query.

    Usage:
        users = await fetchall("SELECT * FROM users WHERE active = $1 LIMIT $2", True, 50)
    """
    async with get_connection() as conn:
        rows = await conn.fetch(query, *args)
        return [dict(row) for row in rows]


async def fetchval(query: str, *args) -> Any:
    """Fetch a single value (e.g., COUNT, MAX, a single column)."""
    async with get_connection() as conn:
        return await conn.fetchval(query, *args)


async def execute(query: str, *args) -> str:
    """
    Execute a DML statement (INSERT, UPDATE, DELETE). Returns status string.

    Usage:
        await execute("UPDATE users SET active = $1 WHERE id = $2", False, user_id)
    """
    async with get_connection() as conn:
        return await conn.execute(query, *args)


async def executemany(query: str, args_list: list[tuple]) -> None:
    """Execute a statement for multiple sets of arguments (bulk operations)."""
    async with get_connection() as conn:
        await conn.executemany(query, args_list)


# ── Transaction Support ───────────────────────────────────────────────────────
@asynccontextmanager
async def transaction():
    """
    Context manager for atomic transactions.

    Usage:
        async with transaction() as conn:
            await conn.execute("INSERT INTO orders ...")
            await conn.execute("UPDATE inventory SET stock = stock - $1 ...", qty)
    """
    async with get_connection() as conn:
        async with conn.transaction():
            yield conn


# ── Schema Operations (use in migrations) ────────────────────────────────────
async def table_exists(table_name: str, schema: str = "public") -> bool:
    """Check if a table exists."""
    result = await fetchval(
        "SELECT EXISTS(SELECT 1 FROM information_schema.tables "
        "WHERE table_schema = $1 AND table_name = $2)",
        schema, table_name
    )
    return result


async def run_migration(sql: str) -> None:
    """Execute a migration SQL statement."""
    async with get_connection() as conn:
        await conn.execute(sql)
    print(f"Migration executed: {sql[:80]}...")


# ── Common Patterns ───────────────────────────────────────────────────────────
async def insert_returning(table: str, data: dict) -> dict:
    """
    Insert a row and return the complete inserted record.

    Usage:
        user = await insert_returning("users", {"email": "x@x.com", "name": "Alice"})
    """
    columns = list(data.keys())
    placeholders = [f"${i+1}" for i in range(len(columns))]
    query = (
        f"INSERT INTO {table} ({', '.join(columns)}) "
        f"VALUES ({', '.join(placeholders)}) "
        f"RETURNING *"
    )
    return await fetchone(query, *data.values())


async def update_returning(table: str, id: str, data: dict, id_column: str = "id") -> dict | None:
    """
    Update a row by ID and return the updated record.

    Usage:
        user = await update_returning("users", user_id, {"name": "Bob"})
    """
    data["updated_at"] = datetime.now(timezone.utc)
    set_clause = ", ".join(f"{col} = ${i+2}" for i, col in enumerate(data.keys()))
    query = (
        f"UPDATE {table} SET {set_clause} "
        f"WHERE {id_column} = $1 "
        f"RETURNING *"
    )
    return await fetchone(query, id, *data.values())


async def soft_delete(table: str, id: str, id_column: str = "id") -> dict | None:
    """Set deleted_at instead of physically deleting the row."""
    return await update_returning(table, id, {"deleted_at": datetime.now(timezone.utc)}, id_column)


async def paginate(
    table: str,
    where: str = "1=1",
    args: list = None,
    order_by: str = "created_at DESC",
    page: int = 1,
    page_size: int = 20,
    select: str = "*",
) -> dict:
    """
    Paginated query with total count.

    Returns: {"data": [...], "total": N, "page": N, "page_size": N, "total_pages": N}

    Usage:
        result = await paginate("users", where="active = $1", args=[True], page=2)
    """
    args = args or []
    offset = (page - 1) * page_size
    total_args_count = len(args)

    count_query = f"SELECT COUNT(*) FROM {table} WHERE {where}"
    total = await fetchval(count_query, *args)

    data_query = (
        f"SELECT {select} FROM {table} WHERE {where} "
        f"ORDER BY {order_by} "
        f"LIMIT ${total_args_count + 1} OFFSET ${total_args_count + 2}"
    )
    rows = await fetchall(data_query, *args, page_size, offset)

    return {
        "data": rows,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": -(-total // page_size),  # ceiling division
    }


# ── Health Check ──────────────────────────────────────────────────────────────
async def ping() -> bool:
    """Check if PostgreSQL connection is alive."""
    try:
        result = await fetchval("SELECT 1")
        return result == 1
    except Exception:
        return False


# ── Schema Bootstrap (run once on startup) ────────────────────────────────────
BOOTSTRAP_SQL = """
-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- Example: users table
CREATE TABLE IF NOT EXISTS users (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email       VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    name        VARCHAR(100) NOT NULL,
    role        VARCHAR(50) NOT NULL DEFAULT 'user',
    active      BOOLEAN NOT NULL DEFAULT TRUE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    deleted_at  TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
CREATE INDEX IF NOT EXISTS idx_users_active ON users(id) WHERE deleted_at IS NULL;

-- Auto-update updated_at trigger
CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER AS $$
BEGIN NEW.updated_at = NOW(); RETURN NEW; END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS users_updated_at ON users;
CREATE TRIGGER users_updated_at
    BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();
"""


async def bootstrap_schema():
    """Create base schema. Safe to run multiple times (IF NOT EXISTS)."""
    async with get_connection() as conn:
        await conn.execute(BOOTSTRAP_SQL)
    print("Schema bootstrapped.")
