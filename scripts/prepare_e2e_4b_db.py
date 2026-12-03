"""Create a protected pre-test backup and isolated, clean-history E2E DB copy."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "test_results" / "e2e_4b"
SOURCE_DB = ROOT / "storage" / "app.db"
BACKUP_DB = ARTIFACTS / "main_before.db"
TEST_DB = ARTIFACTS / "e2e_test.db"


def snapshot(path: Path) -> dict:
    connection = sqlite3.connect(f"file:{path.resolve()}?mode=ro", uri=True)
    try:
        schema_rows = list(connection.execute(
            "SELECT type,name,sql FROM sqlite_master "
            "WHERE type IN ('table','index','trigger','view') ORDER BY type,name"
        ))
        tables = [row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )]
        row_hash = hashlib.sha256()
        counts = {}
        for table in tables:
            counts[table] = connection.execute(
                f'SELECT COUNT(*) FROM "{table}"'
            ).fetchone()[0]
            for row in connection.execute(f'SELECT * FROM "{table}" ORDER BY rowid'):
                values = [
                    {"blob_sha256": hashlib.sha256(value).hexdigest()}
                    if isinstance(value, bytes) else value
                    for value in row
                ]
                row_hash.update(json.dumps(values, ensure_ascii=False, default=str).encode())
                row_hash.update(b"\n")
        return {
            "file_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "schema_sha256": hashlib.sha256(
                json.dumps(schema_rows, ensure_ascii=False, default=str).encode()
            ).hexdigest(),
            "data_sha256": row_hash.hexdigest(),
            "counts": counts,
            "integrity_check": connection.execute("PRAGMA integrity_check").fetchone()[0],
            "foreign_key_violations": connection.execute("PRAGMA foreign_key_check").fetchall(),
        }
    finally:
        connection.close()


def backup(source_path: Path, target_path: Path) -> None:
    if target_path.exists():
        target_path.unlink()
    source = sqlite3.connect(f"file:{source_path.resolve()}?mode=ro", uri=True)
    target = sqlite3.connect(target_path.resolve())
    try:
        source.backup(target)
    finally:
        target.close()
        source.close()


def main() -> int:
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    backup(SOURCE_DB, BACKUP_DB)
    backup(BACKUP_DB, TEST_DB)
    connection = sqlite3.connect(TEST_DB)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("DELETE FROM lan_kiem_tra")
        connection.commit()
    finally:
        connection.close()

    manifest = {
        "source_database": str(SOURCE_DB.relative_to(ROOT)),
        "source_file_sha256": hashlib.sha256(SOURCE_DB.read_bytes()).hexdigest(),
        "pretest_backup": str(BACKUP_DB.relative_to(ROOT)),
        "isolated_test_database": str(TEST_DB.relative_to(ROOT)),
        "main_before": snapshot(BACKUP_DB),
        "test_copy_after_history_cleanup": snapshot(TEST_DB),
        "test_copy_history_rows_removed": snapshot(BACKUP_DB)["counts"].get("lan_kiem_tra", 0),
        "schema_changed": False,
    }
    if manifest["main_before"]["integrity_check"] != "ok":
        raise RuntimeError("Pre-test database backup failed integrity_check")
    if manifest["main_before"]["foreign_key_violations"]:
        raise RuntimeError("Pre-test database backup has foreign key violations")
    if manifest["test_copy_after_history_cleanup"]["schema_sha256"] != manifest["main_before"]["schema_sha256"]:
        raise RuntimeError("Test DB schema does not match the main DB backup")
    if manifest["test_copy_after_history_cleanup"]["integrity_check"] != "ok":
        raise RuntimeError("Test DB failed integrity_check after history cleanup")
    if manifest["test_copy_after_history_cleanup"]["foreign_key_violations"]:
        raise RuntimeError("Test DB has foreign key violations after history cleanup")
    for table in ("nguoi_dung", "tai_lieu_tham_chieu", "phien_ban_tai_lieu", "doan_tham_chieu", "vector_nhung"):
        if manifest["test_copy_after_history_cleanup"]["counts"].get(table) != manifest["main_before"]["counts"].get(table):
            raise RuntimeError(f"Test copy unexpectedly changed {table}")
    (ARTIFACTS / "pretest_db_state.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
