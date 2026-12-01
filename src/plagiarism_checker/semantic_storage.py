
import sqlite3
import numpy as np

from .database import get_connection, managed_connection
from .semantic_matching import (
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


def save_reference_embedding(ma_doan, vector):
    """
    Lưu hoặc cập nhật embedding của một đoạn tham chiếu.

    Tái sử dụng bảng vector_nhung hiện có.
    Không tạo thêm bảng.
    """

    blob = vector_to_blob(vector)

    with managed_connection() as connection:

        existing = connection.execute(
            """
            SELECT ma_vector_nhung
            FROM vector_nhung
            WHERE ma_doan = ?
              AND ten_mo_hinh = ?
              AND phien_ban_mo_hinh = ?
            ORDER BY ma_vector_nhung DESC
            LIMIT 1
            """,
            (
                ma_doan,
                MODEL_NAME,
                MODEL_REVISION
            )
        ).fetchone()

        if existing:
            connection.execute(
                """
                UPDATE vector_nhung
                SET dinh_dang_vector = ?,
                    da_chuan_hoa_l2 = 1,
                    so_chieu = ?,
                    du_lieu_vector = ?,
                    ngay_tao = CURRENT_TIMESTAMP
                WHERE ma_vector_nhung = ?
                """,
                (
                    VECTOR_FORMAT,
                    EMBEDDING_DIMENSION,
                    sqlite3.Binary(blob),
                    existing[0]
                )
            )

        else:
            connection.execute(
                """
                INSERT INTO vector_nhung (
                    ma_doan,
                    ten_mo_hinh,
                    phien_ban_mo_hinh,
                    dinh_dang_vector,
                    da_chuan_hoa_l2,
                    so_chieu,
                    du_lieu_vector
                )
                VALUES (?, ?, ?, ?, 1, ?, ?)
                """,
                (
                    ma_doan,
                    MODEL_NAME,
                    MODEL_REVISION,
                    VECTOR_FORMAT,
                    EMBEDDING_DIMENSION,
                    sqlite3.Binary(blob)
                )
            )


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
            WHERE vn.ten_mo_hinh = ?
              AND vn.phien_ban_mo_hinh = ?
              AND vn.so_chieu = ?
              AND vn.dinh_dang_vector = ?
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
