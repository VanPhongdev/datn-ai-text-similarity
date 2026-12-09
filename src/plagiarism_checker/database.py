import sqlite3
import os
from pathlib import Path
from contextlib import contextmanager


PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DATABASE_PATH = Path(
    os.environ.get(
        "PLAGIARISM_DATABASE_PATH",
        str(PROJECT_ROOT / "storage" / "app.db"),
    )
).resolve()
SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def _migrate_nguoi_dung_roles(connection: sqlite3.Connection) -> None:
    """Map legacy warehouse-manager accounts to admin without rebuilding the table."""
    row = connection.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'nguoi_dung'"
    ).fetchone()
    if not row or not row[0] or "warehouse_manager" not in row[0]:
        return

    connection.execute(
        """UPDATE nguoi_dung SET vai_tro = 'admin'
           WHERE vai_tro = 'warehouse_manager'"""
    )
    connection.commit()


def initialize_schema(database_path: Path | None = None) -> None:
    """Create the application tables if they have not been initialized."""
    connection = get_connection(database_path)
    try:
        connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        _migrate_nguoi_dung_roles(connection)
    finally:
        connection.close()

@contextmanager
def managed_connection():
    connection = get_connection()

    try:
        yield connection
        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()

def get_connection(database_path: Path | None = None) -> sqlite3.Connection:
    path = DATABASE_PATH if database_path is None else database_path
    path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(path)
    connection.execute("PRAGMA foreign_keys = ON")

    foreign_keys = connection.execute("PRAGMA foreign_keys").fetchone()[0]
    if foreign_keys != 1:
        connection.close()
        raise RuntimeError("Khong the bat khoa ngoai cho ket noi SQLite")

    return connection
