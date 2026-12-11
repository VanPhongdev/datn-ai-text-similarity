"""Account persistence through the shared database connection."""

from plagiarism_checker.db.database import managed_connection, insert_id, is_unique_violation


class UserRepositoryError(RuntimeError):
    pass


def _user_dict(row):
    if row is None:
        return None
    keys = ("ma_nguoi_dung", "ten_dang_nhap", "mat_khau_bam", "ten_hien_thi",
            "email", "vai_tro", "trang_thai", "ngay_tao", "ngay_cap_nhat",
            "lan_dang_nhap_cuoi")
    return dict(zip(keys, row))


_USER_COLUMNS = "ma_nguoi_dung, ten_dang_nhap, mat_khau_bam, ten_hien_thi, email, vai_tro, trang_thai, ngay_tao, ngay_cap_nhat, lan_dang_nhap_cuoi"


def get_user_by_username(username: str):
    with managed_connection() as con:
        return _user_dict(con.execute(
            f"SELECT {_USER_COLUMNS} FROM nguoi_dung WHERE lower(ten_dang_nhap COLLATE \"C\") = lower(%s COLLATE \"C\")",
            (username.strip(),),
        ).fetchone())


def get_user_by_id(user_id: int):
    with managed_connection() as con:
        return _user_dict(con.execute(
            f"SELECT {_USER_COLUMNS} FROM nguoi_dung WHERE ma_nguoi_dung = %s", (user_id,)
        ).fetchone())


def get_user_access(user_id: int):
    with managed_connection() as con:
        return con.execute(
            "SELECT vai_tro, trang_thai FROM nguoi_dung WHERE ma_nguoi_dung = %s", (user_id,)
        ).fetchone()


def username_or_email_exists(username: str, email: str | None, exclude_id: int | None = None) -> bool:
    with managed_connection() as con:
        query = "SELECT 1 FROM nguoi_dung WHERE (lower(ten_dang_nhap COLLATE \"C\") = lower(%s COLLATE \"C\") OR (%s IS NOT NULL AND lower(email COLLATE \"C\") = lower(%s COLLATE \"C\")))"
        params = [username.strip(), email.strip() if email else None, email.strip() if email else None]
        if exclude_id is not None:
            query += " AND ma_nguoi_dung != %s"
            params.append(exclude_id)
        return con.execute(query + " LIMIT 1", params).fetchone() is not None


def create_user(username: str, password_hash: str, display_name: str, email: str | None) -> int:
    try:
        with managed_connection(write=True) as con:
            return insert_id(con, "ma_nguoi_dung",
                "INSERT INTO nguoi_dung (ten_dang_nhap, mat_khau_bam, ten_hien_thi, email, vai_tro, trang_thai) VALUES (%s, %s, %s, %s, 'user', 'active')",
                (username.strip(), password_hash, display_name.strip(), email.strip() if email else None),
            )
    except Exception as exc:
        if is_unique_violation(exc):
            raise UserRepositoryError("Tên đăng nhập hoặc email đã được sử dụng.") from exc
        raise


def record_login(user_id: int) -> dict | None:
    with managed_connection(write=True) as con:
        return _user_dict(con.execute(
            f"""UPDATE nguoi_dung
                SET lan_dang_nhap_cuoi = date_trunc('second', statement_timestamp() AT TIME ZONE 'UTC')
                WHERE ma_nguoi_dung = %s AND trang_thai = 'active'
                RETURNING {_USER_COLUMNS}""",
            (user_id,),
        ).fetchone())


def update_profile(user_id: int, display_name: str, email: str | None) -> None:
    try:
        with managed_connection(write=True) as con:
            con.execute("UPDATE nguoi_dung SET ten_hien_thi = %s, email = %s, ngay_cap_nhat = date_trunc('second', statement_timestamp() AT TIME ZONE 'UTC') WHERE ma_nguoi_dung = %s",
                        (display_name.strip(), email.strip() if email else None, user_id))
    except Exception as exc:
        if is_unique_violation(exc):
            raise UserRepositoryError("Email này đã được tài khoản khác sử dụng.") from exc
        raise


def update_password(user_id: int, password_hash: str) -> None:
    with managed_connection(write=True) as con:
        con.execute("UPDATE nguoi_dung SET mat_khau_bam = %s, ngay_cap_nhat = date_trunc('second', statement_timestamp() AT TIME ZONE 'UTC') WHERE ma_nguoi_dung = %s", (password_hash, user_id))


def count_active_admins() -> int:
    with managed_connection() as con:
        return int(con.execute("SELECT COUNT(*) FROM nguoi_dung WHERE vai_tro = 'admin' AND trang_thai = 'active'").fetchone()[0])


def count_admin_accounts() -> int:
    with managed_connection() as con:
        return int(con.execute("SELECT COUNT(*) FROM nguoi_dung WHERE vai_tro = 'admin'").fetchone()[0])


def create_initial_admin(username: str, password_hash: str, display_name: str, email: str) -> int:
    """Create the sole initial admin account; admins already manage the corpus."""
    try:
        with managed_connection(write=True) as con:
            if con.execute("SELECT 1 FROM nguoi_dung WHERE vai_tro = 'admin' LIMIT 1").fetchone():
                raise UserRepositoryError("Database đã có tài khoản admin; không tạo thêm tài khoản đặc quyền.")
            return insert_id(con, "ma_nguoi_dung",
                """INSERT INTO nguoi_dung (
                       ten_dang_nhap, mat_khau_bam, ten_hien_thi, email, vai_tro, trang_thai
                   ) VALUES (%s, %s, %s, %s, 'admin', 'active')""",
                (username, password_hash, display_name, email),
            )
    except UserRepositoryError:
        raise
    except Exception as exc:
        if is_unique_violation(exc):
            raise UserRepositoryError("Tên đăng nhập hoặc email đã được sử dụng.") from exc
        raise


def bootstrap_first_admin(username: str) -> None:
    """Promote one active account only when this database has no active admin."""
    with managed_connection(write=True) as con:
        if con.execute("SELECT 1 FROM nguoi_dung WHERE vai_tro = 'admin' AND trang_thai = 'active' LIMIT 1").fetchone():
            raise UserRepositoryError("Database đã có quản trị viên hoạt động.")
        cur = con.execute(
            "UPDATE nguoi_dung SET vai_tro = 'admin', ngay_cap_nhat = date_trunc('second', statement_timestamp() AT TIME ZONE 'UTC') WHERE lower(ten_dang_nhap COLLATE \"C\") = lower(%s COLLATE \"C\") AND trang_thai = 'active'",
            (username.strip(),),
        )
        if cur.rowcount != 1:
            raise UserRepositoryError("Không tìm thấy tài khoản đang hoạt động với tên đăng nhập này.")


def set_user_status(target_id: int, status: str, acting_id: int) -> None:
    if status not in ("active", "disabled"):
        raise ValueError("Trạng thái không hợp lệ.")
    with managed_connection(write=True) as con:
        target = con.execute("SELECT vai_tro, trang_thai FROM nguoi_dung WHERE ma_nguoi_dung = %s", (target_id,)).fetchone()
        if not target:
            raise UserRepositoryError("Không tìm thấy tài khoản.")
        if target_id == acting_id and status == "disabled":
            raise UserRepositoryError("Bạn không thể khóa tài khoản đang đăng nhập.")
        if target[0] == "admin" and target[1] == "active" and status == "disabled":
            count = con.execute("SELECT COUNT(*) FROM nguoi_dung WHERE vai_tro = 'admin' AND trang_thai = 'active'").fetchone()[0]
            if count <= 1:
                raise UserRepositoryError("Không thể khóa quản trị viên hoạt động cuối cùng.")
        con.execute("UPDATE nguoi_dung SET trang_thai = %s, ngay_cap_nhat = date_trunc('second', statement_timestamp() AT TIME ZONE 'UTC') WHERE ma_nguoi_dung = %s", (status, target_id))


VALID_ROLES = ("user", "admin")
ROLE_LABELS = {
    "user": "Người dùng",
    "admin": "Quản trị viên",
}


def set_user_role(target_id: int, role: str, acting_id: int) -> None:
    if role not in VALID_ROLES:
        raise ValueError("Vai trò không hợp lệ.")
    with managed_connection(write=True) as con:
        target = con.execute("SELECT vai_tro, trang_thai FROM nguoi_dung WHERE ma_nguoi_dung = %s", (target_id,)).fetchone()
        if not target:
            raise UserRepositoryError("Không tìm thấy tài khoản.")
        if target_id == acting_id and role != "admin":
            raise UserRepositoryError("Bạn không thể tự hạ quyền quản trị của chính mình.")
        if target[0] == "admin" and target[1] == "active" and role != "admin":
            count = con.execute("SELECT COUNT(*) FROM nguoi_dung WHERE vai_tro = 'admin' AND trang_thai = 'active'").fetchone()[0]
            if count <= 1:
                raise UserRepositoryError("Không thể hạ quyền quản trị viên hoạt động cuối cùng.")
        con.execute("UPDATE nguoi_dung SET vai_tro = %s, ngay_cap_nhat = date_trunc('second', statement_timestamp() AT TIME ZONE 'UTC') WHERE ma_nguoi_dung = %s", (role, target_id))


def list_users_with_stats(
    search: str = "",
    role_filter: str = "all",
    status_filter: str = "all",
) -> list[dict]:
    clauses = ["1 = 1"]
    params: list = []
    cleaned = search.strip()
    if cleaned:
        pattern = f"%{cleaned}%"
        clauses.append("(nd.ten_dang_nhap COLLATE \"C\" ILIKE %s ESCAPE '' OR nd.ten_hien_thi COLLATE \"C\" ILIKE %s ESCAPE '' OR COALESCE(nd.email, '') COLLATE \"C\" ILIKE %s ESCAPE '')")
        params.extend([pattern, pattern, pattern])
    if role_filter in VALID_ROLES:
        clauses.append("nd.vai_tro = %s")
        params.append(role_filter)
    if status_filter in ("active", "disabled"):
        clauses.append("nd.trang_thai = %s")
        params.append(status_filter)

    sql = f"""
        SELECT
            nd.ma_nguoi_dung,
            nd.ten_dang_nhap,
            nd.ten_hien_thi,
            nd.email,
            nd.vai_tro,
            nd.trang_thai,
            nd.ngay_tao,
            nd.lan_dang_nhap_cuoi,
            COUNT(lkt.ma_lan_kiem_tra) AS so_luot_kiem_tra,
            COALESCE(AVG(lkt.diem_tong_the), 0.0) AS diem_tb
        FROM nguoi_dung nd
        LEFT JOIN lan_kiem_tra lkt
            ON lkt.ma_nguoi_dung = nd.ma_nguoi_dung
        WHERE {' AND '.join(clauses)}
        GROUP BY nd.ma_nguoi_dung
        ORDER BY nd.ma_nguoi_dung ASC
    """
    with managed_connection() as con:
        rows = con.execute(sql, params).fetchall()

    return [
        {
            "ma_nguoi_dung": int(r[0]),
            "ten_dang_nhap": r[1],
            "ten_hien_thi": r[2],
            "email": r[3] or "",
            "vai_tro": r[4],
            "trang_thai": r[5],
            "ngay_tao": r[6],
            "lan_dang_nhap_cuoi": r[7] or "",
            "so_luot_kiem_tra": int(r[8] or 0),
            "diem_tb": round(float(r[9] or 0.0), 2),
        }
        for r in rows
    ]


def get_admin_system_stats() -> dict:
    with managed_connection() as con:
        user_row = con.execute(
            """
            SELECT
                COUNT(*) AS total_users,
                SUM(CASE WHEN trang_thai = 'active' THEN 1 ELSE 0 END) AS active_users,
                SUM(CASE WHEN vai_tro = 'admin' THEN 1 ELSE 0 END) AS admin_users
            FROM nguoi_dung
            """
        ).fetchone()
        check_row = con.execute(
            """
            SELECT
                COUNT(*) AS total_checks,
                SUM(CASE WHEN trang_thai = 'success' THEN 1 ELSE 0 END) AS success_checks,
                SUM(CASE WHEN trang_thai = 'failed' THEN 1 ELSE 0 END) AS failed_checks,
                COALESCE(AVG(diem_tong_the), 0.0) AS avg_overlap,
                COALESCE(AVG(thoi_gian_xu_ly_ms), 0.0) AS avg_latency_ms
            FROM lan_kiem_tra
            """
        ).fetchone()
        ref_row = con.execute(
            """
            SELECT
                COUNT(*) AS total_docs,
                SUM(CASE WHEN dang_hoat_dong = 1 THEN 1 ELSE 0 END) AS active_docs
            FROM tai_lieu_tham_chieu
            """
        ).fetchone()

    return {
        "total_users": int(user_row[0] or 0),
        "active_users": int(user_row[1] or 0),
        "admin_users": int(user_row[2] or 0),
        "total_checks": int(check_row[0] or 0),
        "success_checks": int(check_row[1] or 0),
        "failed_checks": int(check_row[2] or 0),
        "avg_overlap": round(float(check_row[3] or 0.0), 2),
        "avg_latency_ms": round(float(check_row[4] or 0.0), 1),
        "total_docs": int(ref_row[0] or 0),
        "active_docs": int(ref_row[1] or 0),
    }


def list_recent_checks_admin(
    limit: int = 100,
    search_query: str = "",
    status_filter: str = "all",
    source_filter: str = "all",
) -> list[dict]:
    clauses = ["1 = 1"]
    params: list = []

    cleaned = (search_query or "").strip()
    if cleaned:
        pattern = f"%{cleaned}%"
        clauses.append(
            """(
                CAST(lkt.ma_lan_kiem_tra AS TEXT) COLLATE \"C\" ILIKE %s ESCAPE ''
                OR nd.ten_dang_nhap COLLATE \"C\" ILIKE %s ESCAPE ''
                OR nd.ten_hien_thi COLLATE \"C\" ILIKE %s ESCAPE ''
                OR COALESCE(lkt.ten_tap_tin_dau_vao, '') COLLATE \"C\" ILIKE %s ESCAPE ''
            )"""
        )
        params.extend([pattern, pattern, pattern, pattern])

    if status_filter in ("pending", "success", "failed"):
        clauses.append("lkt.trang_thai = %s")
        params.append(status_filter)

    if source_filter in ("paste", "upload"):
        clauses.append("lkt.loai_nguon_dau_vao = %s")
        params.append(source_filter)

    params.append(int(limit))

    with managed_connection() as con:
        rows = con.execute(
            f"""
            SELECT
                lkt.ma_lan_kiem_tra,
                nd.ten_dang_nhap,
                nd.ten_hien_thi,
                COALESCE(lkt.ngay_hoan_thanh, lkt.ngay_tao) AS thoi_gian,
                lkt.loai_nguon_dau_vao,
                lkt.ten_tap_tin_dau_vao,
                lkt.trang_thai,
                COALESCE(lkt.diem_tong_the, 0.0) AS diem_tong_the,
                COALESCE(lkt.thoi_gian_xu_ly_ms, 0) AS thoi_gian_xu_ly_ms
            FROM lan_kiem_tra lkt
            JOIN nguoi_dung nd
                ON nd.ma_nguoi_dung = lkt.ma_nguoi_dung
            WHERE {' AND '.join(clauses)}
            ORDER BY lkt.ma_lan_kiem_tra DESC
            LIMIT %s
            """,
            params,
        ).fetchall()

    return [
        {
            "ma_lan_kiem_tra": int(r[0]),
            "ten_dang_nhap": r[1],
            "ten_hien_thi": r[2],
            "thoi_gian": r[3],
            "loai_nguon_dau_vao": r[4],
            "ten_tap_tin_dau_vao": r[5],
            "trang_thai": r[6],
            "diem_tong_the": round(float(r[7] or 0.0), 2),
            "thoi_gian_xu_ly_ms": int(r[8] or 0),
        }
        for r in rows
    ]
