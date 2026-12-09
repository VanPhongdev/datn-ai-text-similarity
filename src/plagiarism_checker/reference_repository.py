"""Repository for reference documents, versions, segments, and their vectors."""

import hashlib
import sqlite3

from .database import managed_connection
from .semantic_matching import EMBEDDING_DIMENSION, MODEL_NAME, MODEL_REVISION


class ReferenceRepositoryError(RuntimeError):
    """Base error for reference-corpus persistence operations."""


class ReferenceDocumentNotFound(ReferenceRepositoryError):
    pass


class ReferenceDocumentConflict(ReferenceRepositoryError):
    pass


class DuplicateReferenceContent(ReferenceDocumentConflict):
    pass


class ReferenceDocumentStateError(ReferenceRepositoryError):
    pass


def _insert_or_update_embedding(
    connection,
    segment_id: int,
    embedding_blob: bytes,
    model_name: str,
    model_revision: str,
    dimension: int,
) -> None:
    existing = connection.execute(
        """SELECT ma_vector_nhung FROM vector_nhung
           WHERE ma_doan = ? AND ten_mo_hinh = ? AND phien_ban_mo_hinh = ?
           ORDER BY ma_vector_nhung DESC LIMIT 1""",
        (segment_id, model_name, model_revision),
    ).fetchone()
    if existing:
        connection.execute(
            """UPDATE vector_nhung
               SET dinh_dang_vector = 'float32', da_chuan_hoa_l2 = 1,
                   so_chieu = ?, du_lieu_vector = ?, ngay_tao = CURRENT_TIMESTAMP
               WHERE ma_vector_nhung = ?""",
            (dimension, sqlite3.Binary(embedding_blob), existing[0]),
        )
    else:
        connection.execute(
            """INSERT INTO vector_nhung (
                   ma_doan, ten_mo_hinh, phien_ban_mo_hinh, dinh_dang_vector,
                   da_chuan_hoa_l2, so_chieu, du_lieu_vector
               ) VALUES (?, ?, ?, 'float32', 1, ?, ?)""",
            (segment_id, model_name, model_revision, dimension, sqlite3.Binary(embedding_blob)),
        )


def _insert_version_and_segment(
    connection,
    document_id: int,
    version_number: int,
    original_text: str,
    normalized_text: str,
    content_hash: str,
    note: str | None,
    created_by: int | None,
    source_filename: str | None,
    source_type: str,
) -> tuple[int, int]:
    cursor = connection.execute(
        """INSERT INTO phien_ban_tai_lieu (
               ma_tai_lieu, so_phien_ban, ten_tap_tin_nguon, loai_nguon,
               van_ban_goc, van_ban_chuan_hoa, hash_noi_dung,
               ghi_chu_thay_doi, ma_nguoi_tao
           ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (document_id, version_number, source_filename, source_type, original_text,
         normalized_text, content_hash, note, created_by),
    )
    version_id = int(cursor.lastrowid)
    segment_cursor = connection.execute(
        """INSERT INTO doan_tham_chieu (
               ma_phien_ban_tai_lieu, loai_phan_doan, thu_tu_doan,
               noi_dung_goc, noi_dung_chuan_hoa, vi_tri_bat_dau, vi_tri_ket_thuc
           ) VALUES (?, 'paragraph', 0, ?, ?, 0, ?)""",
        (version_id, original_text, normalized_text, len(original_text)),
    )
    return version_id, int(segment_cursor.lastrowid)


def add_reference_document(
    title: str,
    description: str | None,
    original_text: str,
    normalized_text: str,
    content_hash: str,
    note: str | None,
    created_by: int,
    source_filename: str | None,
    embedding_blob: bytes,
    model_name: str,
    model_revision: str,
    dimension: int,
    source_type: str = "manual",
    active: bool = True,
    *,
    reject_duplicate_content: bool = False,
) -> dict:
    """Create document + initial version + segment + vector atomically."""
    with managed_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        if reject_duplicate_content and _has_reference_content(connection, content_hash, normalized_text):
            raise DuplicateReferenceContent("Nội dung trùng với một phiên bản đã lưu trong kho.")
        existing_titles = connection.execute(
            "SELECT tieu_de FROM tai_lieu_tham_chieu"
        ).fetchall()
        if any(row[0].strip().casefold() == title.casefold() for row in existing_titles):
            raise ReferenceDocumentConflict("Đã tồn tại tài liệu có cùng tiêu đề.")

        cursor = connection.execute(
            "INSERT INTO tai_lieu_tham_chieu (tieu_de, mo_ta, dang_hoat_dong) VALUES (?, ?, ?)",
            (title, description, 1 if active else 0),
        )
        document_id = int(cursor.lastrowid)
        version_id, segment_id = _insert_version_and_segment(
            connection, document_id, 1, original_text, normalized_text,
            content_hash, note, created_by, source_filename, source_type,
        )
        _insert_or_update_embedding(
            connection, segment_id, embedding_blob, model_name, model_revision, dimension
        )
        return {"ma_tai_lieu": document_id, "ma_phien_ban_tai_lieu": version_id}


def _has_reference_content(connection, content_hash: str, normalized_text: str) -> bool:
    return connection.execute(
        """SELECT 1 FROM phien_ban_tai_lieu
           WHERE hash_noi_dung = ?
              OR (COALESCE(hash_noi_dung, '') = '' AND van_ban_chuan_hoa = ?)
           LIMIT 1""",
        (content_hash, normalized_text),
    ).fetchone() is not None


def reference_content_exists(content_hash: str, normalized_text: str) -> bool:
    with managed_connection() as connection:
        return _has_reference_content(connection, content_hash, normalized_text)


def list_warehouse_versions(source: str, creator: str, start_date, end_date) -> list[dict]:
    columns = (
        "ma_tai_lieu", "tieu_de", "so_phien_ban", "loai_nguon", "ten_tap_tin_nguon",
        "ngay_tao", "nguoi_tao", "ghi_chu_thay_doi",
    )
    with managed_connection() as connection:
        rows = connection.execute(
            """SELECT doc.ma_tai_lieu, doc.tieu_de, v.so_phien_ban, v.loai_nguon,
                      v.ten_tap_tin_nguon, v.ngay_tao,
                      COALESCE(actor.ten_hien_thi, 'Hệ thống'), v.ghi_chu_thay_doi
               FROM phien_ban_tai_lieu AS v
               JOIN tai_lieu_tham_chieu AS doc USING (ma_tai_lieu)
               LEFT JOIN nguoi_dung AS actor ON actor.ma_nguoi_dung = v.ma_nguoi_tao
               WHERE (? = 'all' OR v.loai_nguon = ?)
                 AND (? = '' OR COALESCE(actor.ten_hien_thi, 'Hệ thống') LIKE ?
                             OR actor.ten_dang_nhap LIKE ?)
                 AND (? IS NULL OR date(v.ngay_tao) >= ?)
                 AND (? IS NULL OR date(v.ngay_tao) <= ?)
               ORDER BY v.ngay_tao DESC, v.ma_phien_ban_tai_lieu DESC LIMIT 100""",
            (source, source, creator, f"%{creator}%", f"%{creator}%",
             start_date, start_date, end_date, end_date),
        ).fetchall()
    return [dict(zip(columns, row)) for row in rows]


def create_reference_version(
    document_id: int,
    original_text: str,
    normalized_text: str,
    content_hash: str,
    note: str | None,
    created_by: int,
    source_filename: str | None,
    embedding_blob: bytes,
    model_name: str,
    model_revision: str,
    dimension: int,
    source_type: str = "manual",
) -> dict:
    """Append a version without changing any prior version."""
    with managed_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        if not connection.execute(
            "SELECT 1 FROM tai_lieu_tham_chieu WHERE ma_tai_lieu = ?", (document_id,)
        ).fetchone():
            raise ReferenceDocumentNotFound(f"Không tìm thấy tài liệu #{document_id}.")
        current = connection.execute(
            "SELECT COALESCE(MAX(so_phien_ban), 0) FROM phien_ban_tai_lieu WHERE ma_tai_lieu = ?",
            (document_id,),
        ).fetchone()[0]
        version_id, segment_id = _insert_version_and_segment(
            connection, document_id, int(current) + 1, original_text,
            normalized_text, content_hash, note, created_by,
            source_filename, source_type,
        )
        _insert_or_update_embedding(
            connection, segment_id, embedding_blob, model_name, model_revision, dimension
        )
        connection.execute(
            "UPDATE tai_lieu_tham_chieu SET ngay_cap_nhat = CURRENT_TIMESTAMP WHERE ma_tai_lieu = ?",
            (document_id,),
        )
        return {"ma_tai_lieu": int(document_id), "ma_phien_ban_tai_lieu": version_id,
                "so_phien_ban": int(current) + 1}


def get_latest_version_embedding_state(document_id: int, model_name: str,
                                       model_revision: str, dimension: int) -> dict | None:
    with managed_connection() as connection:
        document = connection.execute(
            "SELECT dang_hoat_dong FROM tai_lieu_tham_chieu WHERE ma_tai_lieu = ?",
            (document_id,),
        ).fetchone()
        if not document:
            return None
        version = connection.execute(
            """SELECT ma_phien_ban_tai_lieu, so_phien_ban FROM phien_ban_tai_lieu
               WHERE ma_tai_lieu = ? ORDER BY so_phien_ban DESC LIMIT 1""",
            (document_id,),
        ).fetchone()
        if not version:
            return {"dang_hoat_dong": bool(document[0]), "ma_phien_ban_tai_lieu": None,
                    "segments": []}
        rows = connection.execute(
            """SELECT dt.ma_doan, dt.noi_dung_chuan_hoa,
                      EXISTS(SELECT 1 FROM vector_nhung vn
                             WHERE vn.ma_doan = dt.ma_doan AND vn.ten_mo_hinh = ?
                               AND vn.phien_ban_mo_hinh = ? AND vn.so_chieu = ?
                               AND vn.dinh_dang_vector = 'float32'
                               AND vn.da_chuan_hoa_l2 = 1) AS has_vector
               FROM doan_tham_chieu dt WHERE dt.ma_phien_ban_tai_lieu = ?
               ORDER BY dt.thu_tu_doan""",
            (model_name, model_revision, dimension, version[0]),
        ).fetchall()
    return {
        "dang_hoat_dong": bool(document[0]),
        "ma_phien_ban_tai_lieu": int(version[0]),
        "so_phien_ban": int(version[1]),
        "segments": [{"ma_doan": int(r[0]), "noi_dung_chuan_hoa": r[1],
                      "has_vector": bool(r[2])} for r in rows],
    }


def activate_reference_document(
    document_id: int,
    expected_version_id: int,
    missing_vectors: dict[int, bytes],
    model_name: str,
    model_revision: str,
    dimension: int,
) -> bool:
    """Activate only if the indexed version is still latest; insert missing vectors atomically."""
    with managed_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        doc = connection.execute(
            "SELECT dang_hoat_dong FROM tai_lieu_tham_chieu WHERE ma_tai_lieu = ?",
            (document_id,),
        ).fetchone()
        if not doc:
            raise ReferenceDocumentNotFound(f"Không tìm thấy tài liệu #{document_id}.")
        latest_id = connection.execute(
            "SELECT ma_phien_ban_tai_lieu FROM phien_ban_tai_lieu WHERE ma_tai_lieu = ? ORDER BY so_phien_ban DESC LIMIT 1",
            (document_id,),
        ).fetchone()
        if not latest_id:
            raise ReferenceDocumentStateError("Tài liệu chưa có phiên bản để kích hoạt.")
        if int(latest_id[0]) != int(expected_version_id):
            raise ReferenceDocumentStateError("Phiên bản mới nhất đã thay đổi; hãy thử kích hoạt lại.")
        segments = connection.execute(
            "SELECT ma_doan FROM doan_tham_chieu WHERE ma_phien_ban_tai_lieu = ?",
            (expected_version_id,),
        ).fetchall()
        if not segments:
            raise ReferenceDocumentStateError("Phiên bản mới nhất chưa có đoạn tham chiếu.")
        changed = not bool(doc[0])
        for (segment_id,) in segments:
            exists = connection.execute(
                """SELECT 1 FROM vector_nhung WHERE ma_doan = ? AND ten_mo_hinh = ?
                   AND phien_ban_mo_hinh = ? AND so_chieu = ?
                   AND dinh_dang_vector = 'float32' AND da_chuan_hoa_l2 = 1 LIMIT 1""",
                (segment_id, model_name, model_revision, dimension),
            ).fetchone()
            if not exists:
                blob = missing_vectors.get(int(segment_id))
                if blob is None:
                    raise ReferenceDocumentStateError("Thiếu embedding cho phiên bản mới nhất.")
                _insert_or_update_embedding(
                    connection, int(segment_id), blob, model_name, model_revision, dimension
                )
        if changed:
            connection.execute(
                "UPDATE tai_lieu_tham_chieu SET dang_hoat_dong = 1, ngay_cap_nhat = CURRENT_TIMESTAMP WHERE ma_tai_lieu = ?",
                (document_id,),
            )
        return changed


def deactivate_reference_document(document_id: int) -> bool:
    with managed_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute(
            "SELECT dang_hoat_dong FROM tai_lieu_tham_chieu WHERE ma_tai_lieu = ?",
            (document_id,),
        ).fetchone()
        if not row:
            raise ReferenceDocumentNotFound(f"Không tìm thấy tài liệu #{document_id}.")
        if not row[0]:
            return False
        connection.execute(
            "UPDATE tai_lieu_tham_chieu SET dang_hoat_dong = 0, ngay_cap_nhat = CURRENT_TIMESTAMP WHERE ma_tai_lieu = ?",
            (document_id,),
        )
        return True


def count_active_reference_documents() -> int:
    with managed_connection() as connection:
        return connection.execute(
            "SELECT COUNT(*) FROM tai_lieu_tham_chieu WHERE dang_hoat_dong = 1"
        ).fetchone()[0]


def get_warehouse_chart_data(model_name: str, revision: str, dimension: int, vector_format: str) -> dict:
    with managed_connection() as connection:
        sources = connection.execute(
            """SELECT version.loai_nguon, COUNT(*)
               FROM tai_lieu_tham_chieu AS doc
               JOIN phien_ban_tai_lieu AS version ON version.ma_phien_ban_tai_lieu = (
                   SELECT latest.ma_phien_ban_tai_lieu FROM phien_ban_tai_lieu AS latest
                   WHERE latest.ma_tai_lieu = doc.ma_tai_lieu
                   ORDER BY latest.so_phien_ban DESC LIMIT 1
               )
               GROUP BY version.loai_nguon
               ORDER BY COUNT(*) DESC, version.loai_nguon"""
        ).fetchall()
        timeline = connection.execute(
            """WITH added AS (
                   SELECT date(ngay_tao) AS day, COUNT(*) AS amount
                   FROM tai_lieu_tham_chieu GROUP BY day
               ), updated AS (
                   SELECT date(ngay_tao) AS day, COUNT(DISTINCT ma_tai_lieu) AS amount
                   FROM phien_ban_tai_lieu WHERE so_phien_ban > 1 GROUP BY day
               ), days AS (
                   SELECT day FROM added UNION SELECT day FROM updated
               )
               SELECT days.day, COALESCE(added.amount, 0), COALESCE(updated.amount, 0)
               FROM days LEFT JOIN added USING (day) LEFT JOIN updated USING (day)
               WHERE days.day IS NOT NULL ORDER BY days.day"""
        ).fetchall()
        required, ready = connection.execute(
            """SELECT COUNT(*), COALESCE(SUM(EXISTS (
                   SELECT 1 FROM vector_nhung AS vector
                   WHERE vector.ma_doan = segment.ma_doan
                     AND vector.ten_mo_hinh = ? AND vector.phien_ban_mo_hinh = ?
                     AND vector.so_chieu = ? AND vector.dinh_dang_vector = ?
                     AND vector.da_chuan_hoa_l2 = 1
               )), 0)
               FROM tai_lieu_tham_chieu AS doc
               JOIN phien_ban_tai_lieu AS version ON version.ma_phien_ban_tai_lieu = (
                   SELECT latest.ma_phien_ban_tai_lieu FROM phien_ban_tai_lieu AS latest
                   WHERE latest.ma_tai_lieu = doc.ma_tai_lieu
                   ORDER BY latest.so_phien_ban DESC LIMIT 1
               )
               JOIN doan_tham_chieu AS segment USING (ma_phien_ban_tai_lieu)
               WHERE doc.dang_hoat_dong = 1""",
            (model_name, revision, dimension, vector_format),
        ).fetchone()
    return {"sources": sources, "timeline": timeline, "required": required, "ready": ready}


def get_warehouse_overview_stats(
    model_name: str, model_revision: str, dimension: int
) -> dict:
    with managed_connection() as connection:
        docs = connection.execute(
            """SELECT COUNT(*),
                      SUM(CASE WHEN dang_hoat_dong = 1 THEN 1 ELSE 0 END),
                      SUM(CASE WHEN dang_hoat_dong = 0 THEN 1 ELSE 0 END)
               FROM tai_lieu_tham_chieu"""
        ).fetchone()
        versions = connection.execute("SELECT COUNT(*) FROM phien_ban_tai_lieu").fetchone()[0]
        segments = connection.execute("SELECT COUNT(*) FROM doan_tham_chieu").fetchone()[0]
        vectors = connection.execute(
            """SELECT COUNT(DISTINCT vn.ma_doan)
               FROM vector_nhung vn
               JOIN doan_tham_chieu dt ON dt.ma_doan = vn.ma_doan
               JOIN phien_ban_tai_lieu pbt ON pbt.ma_phien_ban_tai_lieu = dt.ma_phien_ban_tai_lieu
               JOIN tai_lieu_tham_chieu tlt ON tlt.ma_tai_lieu = pbt.ma_tai_lieu
               WHERE tlt.dang_hoat_dong = 1 AND vn.ten_mo_hinh = ?
                 AND vn.phien_ban_mo_hinh = ? AND vn.so_chieu = ?
                 AND pbt.so_phien_ban = (
                     SELECT MAX(p2.so_phien_ban) FROM phien_ban_tai_lieu p2
                     WHERE p2.ma_tai_lieu = tlt.ma_tai_lieu
                 )""",
            (model_name, model_revision, dimension),
        ).fetchone()[0]
    return {
        "total_docs": int(docs[0] or 0),
        "active_docs": int(docs[1] or 0),
        "inactive_docs": int(docs[2] or 0),
        "total_versions": int(versions or 0),
        "total_segments": int(segments or 0),
        "indexed_active_segments": int(vectors or 0),
    }


def list_reference_documents(
    status: str = "all", search: str = "", source_filter: str = "all",
    limit: int = 100, offset: int = 0,
) -> list[dict]:
    clauses = ["1 = 1"]
    params: list = []
    if status == "active":
        clauses.append("tlt.dang_hoat_dong = 1")
    elif status == "inactive":
        clauses.append("tlt.dang_hoat_dong = 0")
    if source_filter in ("csv", "manual", "upload"):
        clauses.append("COALESCE(latest.loai_nguon, 'N/A') = ?")
        params.append(source_filter)
    cleaned = search.strip()
    if cleaned:
        clauses.append("(CAST(tlt.ma_tai_lieu AS TEXT) LIKE ? OR tlt.tieu_de LIKE ?)")
        pattern = f"%{cleaned}%"
        params.extend([pattern, pattern])
    params.extend([int(limit), int(offset)])
    query = f"""SELECT tlt.ma_tai_lieu, tlt.tieu_de, tlt.mo_ta, tlt.dang_hoat_dong,
                       tlt.ngay_tao, tlt.ngay_cap_nhat,
                       COUNT(DISTINCT pbt.ma_phien_ban_tai_lieu) AS so_phien_ban,
                       MAX(pbt.so_phien_ban) AS phien_ban_moi_nhat,
                       COALESCE(MAX(pbt.ngay_tao), tlt.ngay_cap_nhat, tlt.ngay_tao) AS cap_nhat_gan_nhat,
                       latest.ma_phien_ban_tai_lieu, latest.loai_nguon,
                       latest.ten_tap_tin_nguon, latest.ngay_tao,
                       COALESCE(nd.ten_hien_thi, nd.ten_dang_nhap, 'Hệ thống')
                FROM tai_lieu_tham_chieu tlt
                LEFT JOIN phien_ban_tai_lieu pbt ON pbt.ma_tai_lieu = tlt.ma_tai_lieu
                LEFT JOIN phien_ban_tai_lieu latest
                  ON latest.ma_tai_lieu = tlt.ma_tai_lieu
                 AND latest.so_phien_ban = (SELECT MAX(p2.so_phien_ban)
                    FROM phien_ban_tai_lieu p2 WHERE p2.ma_tai_lieu = tlt.ma_tai_lieu)
                LEFT JOIN nguoi_dung nd ON nd.ma_nguoi_dung = latest.ma_nguoi_tao
                WHERE {' AND '.join(clauses)}
                GROUP BY tlt.ma_tai_lieu
                ORDER BY COALESCE(tlt.ngay_cap_nhat, latest.ngay_tao, tlt.ngay_tao) DESC,
                         tlt.ma_tai_lieu DESC LIMIT ? OFFSET ?"""
    with managed_connection() as connection:
        rows = connection.execute(query, params).fetchall()
    return [{
        "ma_tai_lieu": int(r[0]), "tieu_de": r[1], "mo_ta": r[2],
        "dang_hoat_dong": int(r[3]), "ngay_tao": r[4],
        "ngay_cap_nhat": r[8] or r[5] or r[4],
        "so_phien_ban_hien_co": int(r[6] or 0),
        "ma_phien_ban_hien_tai": int(r[9]) if r[9] is not None else None,
        "so_phien_ban_hien_tai": int(r[7] or 0),
        "phien_ban_moi_nhat": int(r[7]) if r[7] is not None else None,
        "loai_nguon": r[10] or "N/A", "ten_tap_tin_nguon": r[11] or "",
        "nguoi_tao_moi_nhat": r[13] or "Hệ thống",
        "cap_nhat_gan_nhat": r[8],
    } for r in rows]


def get_reference_document_detail(document_id: int) -> dict | None:
    with managed_connection() as connection:
        doc = connection.execute(
            "SELECT ma_tai_lieu, tieu_de, mo_ta, dang_hoat_dong, ngay_tao, ngay_cap_nhat FROM tai_lieu_tham_chieu WHERE ma_tai_lieu = ?",
            (document_id,),
        ).fetchone()
        if not doc:
            return None
        versions = connection.execute(
            """SELECT ma_phien_ban_tai_lieu, so_phien_ban, ten_tap_tin_nguon,
                      loai_nguon, van_ban_goc, van_ban_chuan_hoa, hash_noi_dung,
                      ghi_chu_thay_doi, pbt.ma_nguoi_tao, pbt.ngay_tao,
                      COALESCE(nd.ten_hien_thi, nd.ten_dang_nhap, 'Hệ thống')
               FROM phien_ban_tai_lieu pbt
               LEFT JOIN nguoi_dung nd ON nd.ma_nguoi_dung = pbt.ma_nguoi_tao
               WHERE pbt.ma_tai_lieu = ? ORDER BY pbt.so_phien_ban DESC""",
            (document_id,),
        ).fetchall()
        version_details = []
        for version in versions:
            segments = connection.execute(
                """SELECT dt.ma_doan, dt.loai_phan_doan, dt.thu_tu_doan, dt.noi_dung_goc,
                          dt.noi_dung_chuan_hoa, dt.vi_tri_bat_dau, dt.vi_tri_ket_thuc,
                          EXISTS(SELECT 1 FROM vector_nhung vn WHERE vn.ma_doan = dt.ma_doan
                            AND vn.ten_mo_hinh = ? AND vn.phien_ban_mo_hinh = ?
                            AND vn.so_chieu = ? AND vn.dinh_dang_vector = 'float32'
                            AND vn.da_chuan_hoa_l2 = 1)
                   FROM doan_tham_chieu dt WHERE dt.ma_phien_ban_tai_lieu = ?
                   ORDER BY dt.thu_tu_doan""",
                (MODEL_NAME, MODEL_REVISION, EMBEDDING_DIMENSION, version[0]),
            ).fetchall()
            raw = version[4]
            normalized = version[5]
            content_valid = isinstance(raw, str) and bool(raw.strip()) and isinstance(normalized, str) and bool(normalized.strip())
            hash_valid = not version[6] or (isinstance(normalized, str) and hashlib.sha256(normalized.encode("utf-8")).hexdigest() == version[6])
            version_details.append({
                "ma_phien_ban_tai_lieu": int(version[0]), "so_phien_ban": int(version[1]),
                "ten_tap_tin_nguon": version[2], "loai_nguon": version[3],
                "van_ban_goc": raw, "van_ban_chuan_hoa": normalized,
                "hash_noi_dung": version[6], "ghi_chu_thay_doi": version[7],
                "ma_nguoi_tao": version[8], "ngay_tao": version[9],
                "nguoi_tao": version[10],
                "segments": [{"ma_doan": int(s[0]), "loai_phan_doan": s[1],
                              "thu_tu_doan": int(s[2]), "noi_dung_goc": s[3],
                              "noi_dung_chuan_hoa": s[4], "vi_tri_bat_dau": int(s[5]),
                              "vi_tri_ket_thuc": int(s[6]), "has_vector": bool(s[7])}
                             for s in segments],
                "is_valid": content_valid and hash_valid and bool(segments),
                "validation_issues": [
                    *([] if content_valid else ["Nội dung phiên bản rỗng hoặc không hợp lệ."]),
                    *([] if hash_valid else ["Hash nội dung không khớp."]),
                    *([] if segments else ["Phiên bản chưa có đoạn tham chiếu."]),
                ],
            })
    return {
        "ma_tai_lieu": int(doc[0]), "tieu_de": doc[1], "mo_ta": doc[2],
        "dang_hoat_dong": bool(doc[3]), "ngay_tao": doc[4],
        "ngay_cap_nhat": doc[5], "versions": version_details,
        "latest_version": version_details[0] if version_details else None,
        "current_segments": version_details[0]["segments"] if version_details else [],
    }
