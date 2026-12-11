"""Check the configured PostgreSQL connection without changing database state."""

import sys
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_DIR / ".env", interpolate=False)
sys.path.insert(0, str(BACKEND_DIR / "src"))

import psycopg

from plagiarism_checker.core.config import POSTGRES_DSN_ENV, postgres_dsn


def main() -> int:
    try:
        dsn = postgres_dsn()
        if not dsn or not dsn.strip():
            raise RuntimeError(f"Cần đặt {POSTGRES_DSN_ENV} trong backend/.env.")
        with psycopg.connect(
            dsn,
            connect_timeout=5,
            options="-c search_path=public -c timezone=UTC",
        ) as connection:
            database, user, server, port = connection.execute(
                "SELECT current_database(), current_user, inet_server_addr()::text, inet_server_port()"
            ).fetchone()
            tables = connection.execute(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public' AND table_type = 'BASE TABLE' "
                "ORDER BY table_name"
            ).fetchall()
        print("Kết nối PostgreSQL thành công.")
        print(f"Database: {database}")
        print(f"User: {user}")
        print(f"Server: {server or 'local socket'}:{port or 'n/a'}")
        print(f"Số bảng trong schema public: {len(tables)}")
        for (table_name,) in tables:
            print(f"- {table_name}")
        return 0
    except (psycopg.Error, RuntimeError) as exc:
        # Do not print connection details, which may contain sensitive configuration.
        print(f"Kết nối PostgreSQL thất bại ({type(exc).__name__}).")
        if isinstance(exc, RuntimeError):
            print(str(exc))
        else:
            print("Kiểm tra PostgreSQL đang chạy và thông tin trong backend/.env.")
        return 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
