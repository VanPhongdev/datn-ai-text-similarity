
import numpy as np

from plagiarism_checker.db.database import managed_connection
from plagiarism_checker.matching.semantic_matching import (
    MODEL_NAME,
    MODEL_REVISION,
    EMBEDDING_DIMENSION
)


VECTOR_FORMAT = "float32"


def vector_to_blob(vector):
    """
    Chuyển vector thành BLOB.
    """

    vector = np.asarray(
        vector,
        dtype=np.float32
    )

    if vector.shape != (EMBEDDING_DIMENSION,):
        raise ValueError("Kích thước embedding không hợp lệ.")

    if not np.all(np.isfinite(vector)):
        raise ValueError("Embedding chứa giá trị không hợp lệ.")
    if not np.isclose(np.linalg.norm(vector), 1.0, atol=1e-4):
        raise ValueError("Embedding phải được chuẩn hóa L2 trước khi lưu.")

    return vector.tobytes()


def blob_to_vector(blob, dimension):
    """
    Đọc BLOB và khôi phục vector.
    """

    if dimension != EMBEDDING_DIMENSION:
        raise ValueError("Không đúng số chiều model.")

    vector = np.frombuffer(
        blob,
        dtype=np.float32
    ).copy()

    if vector.shape != (dimension,):
        raise ValueError("Dữ liệu BLOB không hợp lệ.")

    if not np.all(np.isfinite(vector)):
        raise ValueError("Vector chứa giá trị không hợp lệ.")

    return vector


def _pending_reference_segments(connection, segment_id: int | None = None) -> list[dict]:
    rows = connection.execute(
        """SELECT segment.ma_doan, segment.noi_dung_chuan_hoa, segment.thu_tu_doan,
                  doc.ma_tai_lieu, doc.tieu_de
           FROM doan_tham_chieu AS segment
           JOIN phien_ban_tai_lieu AS version USING (ma_phien_ban_tai_lieu)
           JOIN tai_lieu_tham_chieu AS doc USING (ma_tai_lieu)
           WHERE doc.dang_hoat_dong = 1
             AND version.so_phien_ban = (
                 SELECT MAX(newer.so_phien_ban) FROM phien_ban_tai_lieu AS newer
                 WHERE newer.ma_tai_lieu = doc.ma_tai_lieu
             )
             AND NOT EXISTS (
                 SELECT 1 FROM vector_nhung AS vector
                 WHERE vector.ma_doan = segment.ma_doan AND vector.ten_mo_hinh = %s
                   AND vector.phien_ban_mo_hinh = %s AND vector.so_chieu = %s
                   AND vector.dinh_dang_vector = %s AND vector.da_chuan_hoa_l2 = 1
             )
             AND (%s IS NULL OR segment.ma_doan = %s)
           ORDER BY segment.ma_doan""",
        (MODEL_NAME, MODEL_REVISION, EMBEDDING_DIMENSION, VECTOR_FORMAT, segment_id, segment_id),
    ).fetchall()
    keys = ("ma_doan", "noi_dung_chuan_hoa", "thu_tu_doan", "ma_tai_lieu", "tieu_de")
    return [dict(zip(keys, row)) for row in rows]


def list_pending_reference_segments() -> list[dict]:
    with managed_connection() as connection:
        return _pending_reference_segments(connection)


def write_reference_embedding(
    connection,
    segment_id: int,
    embedding_blob: bytes,
    model_name: str,
    model_revision: str,
    dimension: int,
) -> None:
    existing = connection.execute(
        """SELECT ma_vector_nhung FROM vector_nhung
           WHERE ma_doan = %s AND ten_mo_hinh = %s AND phien_ban_mo_hinh = %s
           ORDER BY ma_vector_nhung DESC LIMIT 1""",
        (segment_id, model_name, model_revision),
    ).fetchone()
    if existing:
        connection.execute(
            """UPDATE vector_nhung
               SET dinh_dang_vector = %s, da_chuan_hoa_l2 = 1,
                   so_chieu = %s, du_lieu_vector = %s, ngay_tao = date_trunc('second', statement_timestamp() AT TIME ZONE 'UTC')
               WHERE ma_vector_nhung = %s""",
            (VECTOR_FORMAT, dimension, embedding_blob, existing[0]),
        )
    else:
        connection.execute(
            """INSERT INTO vector_nhung (
                   ma_doan, ten_mo_hinh, phien_ban_mo_hinh, dinh_dang_vector,
                   da_chuan_hoa_l2, so_chieu, du_lieu_vector
               ) VALUES (%s, %s, %s, %s, 1, %s, %s)""",
            (segment_id, model_name, model_revision, VECTOR_FORMAT, dimension, embedding_blob),
        )


def save_reference_embedding(ma_doan, vector, *, only_if_pending: bool = False) -> bool:
    """
    Lưu hoặc cập nhật embedding của một đoạn tham chiếu.

    Tái sử dụng bảng vector_nhung hiện có.
    Không tạo thêm bảng.
    """

    blob = vector_to_blob(vector)

    with managed_connection(write=True) as connection:
        if only_if_pending and not _pending_reference_segments(connection, ma_doan):
            return False

        write_reference_embedding(connection, ma_doan, blob, MODEL_NAME, MODEL_REVISION, EMBEDDING_DIMENSION)
        return True


def get_reference_catalog() -> list[dict]:
    """
    Lấy đầy đủ thông tin tài liệu, phiên bản, đoạn và vector nhúng
    thuộc đúng mô hình đang sử dụng.
    """

    with managed_connection() as connection:

        rows = connection.execute(
            """
            SELECT
                dt.ma_doan,
                pbt.ma_phien_ban_tai_lieu,
                tlt.ma_tai_lieu,
                tlt.tieu_de,
                pbt.so_phien_ban,
                pbt.hash_noi_dung,
                dt.noi_dung_goc,
                dt.noi_dung_chuan_hoa,
                vn.so_chieu,
                vn.du_lieu_vector,
                vn.dinh_dang_vector,
                vn.da_chuan_hoa_l2
            FROM vector_nhung vn
            JOIN doan_tham_chieu dt
                ON vn.ma_doan = dt.ma_doan
            JOIN phien_ban_tai_lieu pbt
                ON dt.ma_phien_ban_tai_lieu =
                   pbt.ma_phien_ban_tai_lieu
            JOIN tai_lieu_tham_chieu tlt
                ON pbt.ma_tai_lieu = tlt.ma_tai_lieu
            WHERE vn.ten_mo_hinh = %s
              AND vn.phien_ban_mo_hinh = %s
              AND vn.so_chieu = %s
              AND vn.dinh_dang_vector = %s
              AND vn.da_chuan_hoa_l2 = 1
              AND tlt.dang_hoat_dong = 1
              AND pbt.so_phien_ban = (
                  SELECT MAX(pbt_moi.so_phien_ban)
                  FROM phien_ban_tai_lieu pbt_moi
                  WHERE pbt_moi.ma_tai_lieu = pbt.ma_tai_lieu
              )
            ORDER BY dt.ma_doan
            """,
            (
                MODEL_NAME,
                MODEL_REVISION,
                EMBEDDING_DIMENSION,
                VECTOR_FORMAT
            )
        ).fetchall()

    catalog = []

    for row in rows:
        (
            ma_doan,
            ma_phien_ban_tai_lieu,
            ma_tai_lieu,
            reference_key,
            so_phien_ban,
            hash_noi_dung,
            noi_dung_goc,
            content,
            dimension,
            blob,
            _fmt,
            _normalized,
        ) = row

        vector = blob_to_vector(
            blob,
            dimension
        )

        if not np.isclose(
            np.linalg.norm(vector),
            1.0,
            atol=1e-4
        ):
            raise ValueError(
                f"Vector của đoạn {ma_doan} chưa chuẩn hóa L2."
            )

        catalog.append({
            "ma_doan": ma_doan,
            "ma_phien_ban_tai_lieu": ma_phien_ban_tai_lieu,
            "ma_tai_lieu": ma_tai_lieu,
            "reference_key": reference_key,
            "so_phien_ban": so_phien_ban,
            "hash_noi_dung": hash_noi_dung or "",
            "noi_dung_goc": noi_dung_goc,
            "noi_dung_chuan_hoa": content,
            "embedding": vector,
        })

    return catalog


def get_reference_embeddings():
    """
    Lấy embedding của các đoạn tham chiếu
    thuộc đúng mô hình đang sử dụng.
    """
    return [
        {
            "ma_doan": row["ma_doan"],
            "reference_key": row["reference_key"],
            "noi_dung_chuan_hoa": row["noi_dung_chuan_hoa"],
            "embedding": row["embedding"],
        }
        for row in get_reference_catalog()
    ]
