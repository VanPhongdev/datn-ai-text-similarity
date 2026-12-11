"""PostgreSQL connections and transaction helpers."""

from contextlib import contextmanager
from datetime import date

import psycopg

from plagiarism_checker.core.config import POSTGRES_DSN_ENV, postgres_dsn

WRITE_LOCK = 381731024


def _application_rows(_cursor):
    return lambda row: tuple(str(value) if isinstance(value, date) else value for value in row)


def get_connection():
    dsn = postgres_dsn()
    if not dsn or not dsn.strip():
        raise RuntimeError(f"Cần đặt {POSTGRES_DSN_ENV} để kết nối PostgreSQL.")
    return psycopg.connect(
        dsn, cursor_factory=psycopg.ClientCursor, row_factory=_application_rows,
        options="-c search_path=public -c timezone=UTC",
    )


def verify_database():
    with get_connection() as connection:
        if connection.execute("SELECT to_regclass('public.nguoi_dung')").fetchone()[0] is None:
            raise RuntimeError("Database PostgreSQL chưa có schema ứng dụng. Xem database/schema.sql.")


def insert_id(connection, column, query, params):
    return connection.execute(f"{query} RETURNING {column}", params).fetchone()[0]


def is_unique_violation(error):
    return isinstance(error, psycopg.errors.UniqueViolation)


@contextmanager
def managed_connection(*, write=False):
    with get_connection() as connection:
        if write:
            connection.execute("SELECT pg_advisory_xact_lock(%s)", (WRITE_LOCK,))
        yield connection
