"""Synchronize reference text and build/reuse the SQLite embedding index."""

import hashlib

from .database import initialize_schema, managed_connection
from .preprocessing import normalize_text
from .semantic_matching import (
    EMBEDDING_DIMENSION,
    MODEL_NAME,
    MODEL_REVISION,
    SentenceBertMatcher,
)
from .semantic_storage import save_reference_embedding


def sync_reference_corpus(reference_records: list[dict]) -> dict:
    """Store dataset references as versioned paragraph segments in SQLite.

    A dataset ``pair_id`` is kept as the document title key so the app can
    map cached vectors back to its displayed reference rows.
    """
    if not isinstance(reference_records, list):
        raise TypeError("reference_records phải là danh sách")

    initialize_schema()
    documents_created = versions_created = segments_created = 0

    with managed_connection() as connection:
        for index, record in enumerate(reference_records):
            raw_text = record.get("reference_text")
            if not isinstance(raw_text, str):
                raise TypeError("reference_text phải là chuỗi")
            normalized = normalize_text(raw_text)
            if not normalized:
                continue

            pair_id = str(record.get("pair_id", index))
            reference_key = f"dataset:{pair_id}"
            content_hash = hashlib.sha256(
                normalized.encode("utf-8")
            ).hexdigest()

            document = connection.execute(
                "SELECT ma_tai_lieu FROM tai_lieu_tham_chieu WHERE tieu_de = ?",
                (reference_key,),
            ).fetchone()
            if document:
                document_id = document[0]
            else:
                cursor = connection.execute(
                    """INSERT INTO tai_lieu_tham_chieu (tieu_de, mo_ta)
                       VALUES (?, ?)""",
                    (reference_key, "Imported from data/experimental/text_pairs.csv"),
                )
                document_id = cursor.lastrowid
                documents_created += 1

            latest_csv = connection.execute(
                """SELECT ma_phien_ban_tai_lieu, so_phien_ban, hash_noi_dung
                   FROM phien_ban_tai_lieu
                   WHERE ma_tai_lieu = ? AND loai_nguon = 'csv'
                   ORDER BY so_phien_ban DESC LIMIT 1""",
                (document_id,),
            ).fetchone()
            latest_version_number = connection.execute(
                "SELECT COALESCE(MAX(so_phien_ban), 0) FROM phien_ban_tai_lieu WHERE ma_tai_lieu = ?",
                (document_id,),
            ).fetchone()[0]

            if latest_csv and latest_csv[2] == content_hash:
                # Compare CSV imports against the last CSV version, not a
                # newer manually-created version. This prevents unchanged CSV
                # data from generating a duplicate version on every startup.
                version_id = latest_csv[0]
            else:
                next_version = int(latest_version_number) + 1
                cursor = connection.execute(
                    """INSERT INTO phien_ban_tai_lieu (
                           ma_tai_lieu, so_phien_ban, loai_nguon,
                           van_ban_goc, van_ban_chuan_hoa, hash_noi_dung
                       ) VALUES (?, ?, 'csv', ?, ?, ?)""",
                    (
                        document_id,
                        next_version,
                        raw_text,
                        normalized,
                        content_hash,
                    ),
                )
                version_id = cursor.lastrowid
                versions_created += 1

            segment = connection.execute(
                """SELECT ma_doan FROM doan_tham_chieu
                   WHERE ma_phien_ban_tai_lieu = ? AND thu_tu_doan = 0""",
                (version_id,),
            ).fetchone()
            if not segment:
                connection.execute(
                    """INSERT INTO doan_tham_chieu (
                           ma_phien_ban_tai_lieu, loai_phan_doan,
                           thu_tu_doan, noi_dung_goc, noi_dung_chuan_hoa,
                           vi_tri_bat_dau, vi_tri_ket_thuc
                       ) VALUES (?, 'paragraph', 0, ?, ?, 0, ?)""",
                    (version_id, raw_text, normalized, len(raw_text)),
                )
                segments_created += 1

    return {
        "documents_created": documents_created,
        "versions_created": versions_created,
        "segments_created": segments_created,
    }


def get_reference_segments() -> list[tuple[int, str]]:
    """Return active, latest-version segments missing the current embedding."""
    with managed_connection() as connection:
        rows = connection.execute(
            """SELECT dt.ma_doan, dt.noi_dung_chuan_hoa
               FROM doan_tham_chieu dt
               JOIN phien_ban_tai_lieu pbt
                 ON dt.ma_phien_ban_tai_lieu = pbt.ma_phien_ban_tai_lieu
               JOIN tai_lieu_tham_chieu tlt
                 ON pbt.ma_tai_lieu = tlt.ma_tai_lieu
               WHERE tlt.dang_hoat_dong = 1
                 AND pbt.so_phien_ban = (
                     SELECT MAX(pbt_moi.so_phien_ban)
                     FROM phien_ban_tai_lieu pbt_moi
                     WHERE pbt_moi.ma_tai_lieu = pbt.ma_tai_lieu
                 )
                 AND NOT EXISTS (
                     SELECT 1 FROM vector_nhung vn
                     WHERE vn.ma_doan = dt.ma_doan
                       AND vn.ten_mo_hinh = ?
                       AND vn.phien_ban_mo_hinh = ?
                       AND vn.so_chieu = ?
                       AND vn.dinh_dang_vector = 'float32'
                       AND vn.da_chuan_hoa_l2 = 1
                 )
               ORDER BY dt.ma_doan""",
            (MODEL_NAME, MODEL_REVISION, EMBEDDING_DIMENSION),
        ).fetchall()
    return rows


def build_reference_index(batch_size: int = 32) -> dict:
    """Encode and persist only reference segments without a current vector."""
    if (
        not isinstance(batch_size, int)
        or isinstance(batch_size, bool)
        or batch_size <= 0
    ):
        raise ValueError("batch_size phải là số nguyên lớn hơn 0")

    segments = get_reference_segments()
    if not segments:
        return {"total": 0, "saved": 0}

    matcher = SentenceBertMatcher()
    saved = 0
    for start in range(0, len(segments), batch_size):
        batch = segments[start : start + batch_size]
        embeddings = matcher.encode([content for _, content in batch])
        for (segment_id, _), embedding in zip(batch, embeddings):
            save_reference_embedding(segment_id, embedding)
            saved += 1

    return {"total": len(segments), "saved": saved}
