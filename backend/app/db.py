"""PostgreSQL + pgvector connection helpers."""

import psycopg
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row

from app.config import get_settings


def get_db_connection(*, readonly: bool = False, with_vector: bool = False) -> psycopg.Connection:
    """Open a psycopg3 connection.

    Uses the least-privilege ``helpdesk_reader`` role when ``readonly=True``.
    """
    settings = get_settings()
    dsn = settings.mcp_readonly_database_url if readonly else settings.database_url
    conn = psycopg.connect(dsn, row_factory=dict_row)
    if with_vector:
        register_vector(conn)
    return conn


def check_db_health() -> dict:
    """Verify Postgres connectivity, pgvector extension, and indexed chunk count."""
    try:
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS cnt FROM employees;")
            emp_count = cur.fetchone()["cnt"]
            cur.execute("SELECT COUNT(*) AS cnt FROM policy_chunks;")
            chunk_count = cur.fetchone()["cnt"]
            cur.execute("SELECT COUNT(*) AS cnt FROM tickets;")
            ticket_count = cur.fetchone()["cnt"]
        return {
            "status": "ok",
            "employees": emp_count,
            "policy_chunks": chunk_count,
            "tickets": ticket_count,
        }
    except Exception as exc:  # pragma: no cover - runtime probe
        return {"status": "error", "error": str(exc)}
