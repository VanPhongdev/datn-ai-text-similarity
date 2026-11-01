import sqlite3
from pathlib import Path

db_path = Path("storage/app.db")

print("Database exists:", db_path.exists())

if db_path.exists():
    connection = sqlite3.connect(db_path)
    connection.execute("PRAGMA foreign_keys = ON")
    tables = connection.execute(
        "SELECT name FROM sqlite_master "
        "WHERE type = 'table' ORDER BY name"
    ).fetchall()

    print("Tables:")
    for table in tables:
        print("-", table[0])

        foreign_keys = connection.execute(
        "PRAGMA foreign_keys"
    ).fetchone()[0]

    print("Foreign keys enabled:", foreign_keys == 1)

    tables_to_check = [
        "phien_ban_tai_lieu",
        "doan_tham_chieu",
        "vector_nhung",
        "lan_kiem_tra",
        "cau_hinh_lan_kiem_tra",
        "doan_dau_vao",
        "ket_qua_so_sanh",
        "doan_tuong_dong",
    ]

    for table in tables_to_check:
        result = connection.execute(
            f"PRAGMA foreign_key_list({table})"
        ).fetchall()
        print(f"{table}: {len(result)} foreign key(s)")

    violations = connection.execute(
        "PRAGMA foreign_key_check"
    ).fetchall()

    print("Foreign key violations:", violations)

    connection.close()