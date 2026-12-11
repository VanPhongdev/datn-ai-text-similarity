"""Synchronize reference text and build/reuse the PostgreSQL embedding index."""

import hashlib

from plagiarism_checker.db.database import managed_connection, insert_id
from plagiarism_checker.nlp.preprocessing import normalize_text
from plagiarism_checker.matching.semantic_matching import SentenceBertMatcher
from plagiarism_checker.repositories.semantic_storage import list_pending_reference_segments, save_reference_embedding


def sync_reference_corpus(reference_records: list[dict]) -> dict:
    """Store dataset references as versioned paragraph segments in PostgreSQL.

    A dataset ``pair_id`` is kept as the document title key so the app can
    map cached vectors back to its displayed reference rows.
    """
    if not isinstance(reference_records, list):
        raise TypeError("reference_records phải là danh sách")

    documents_created = versions_created = segments_created = 0

    with managed_connection(write=True) as connection:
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
                "SELECT ma_tai_lieu FROM tai_lieu_tham_chieu WHERE tieu_de = %s",
                (reference_key,),
            ).fetchone()
            if document:
                document_id = document[0]
            else:
                document_id = insert_id(connection, "ma_tai_lieu",
                    """INSERT INTO tai_lieu_tham_chieu (tieu_de, mo_ta)
                       VALUES (%s, %s)""",
                    (reference_key, "Imported from data/experimental/text_pairs.csv"),
                )
                documents_created += 1

            latest_csv = connection.execute(
                """SELECT ma_phien_ban_tai_lieu, so_phien_ban, hash_noi_dung
                   FROM phien_ban_tai_lieu
                   WHERE ma_tai_lieu = %s AND loai_nguon = 'csv'
                   ORDER BY so_phien_ban DESC LIMIT 1""",
                (document_id,),
            ).fetchone()
            latest_version_number = connection.execute(
                "SELECT COALESCE(MAX(so_phien_ban), 0) FROM phien_ban_tai_lieu WHERE ma_tai_lieu = %s",
                (document_id,),
            ).fetchone()[0]

            if latest_csv and latest_csv[2] == content_hash:
                # Compare CSV imports against the last CSV version, not a
                # newer manually-created version. This prevents unchanged CSV
                # data from generating a duplicate version on every startup.
                version_id = latest_csv[0]
            else:
                next_version = int(latest_version_number) + 1
                version_id = insert_id(connection, "ma_phien_ban_tai_lieu",
                    """INSERT INTO phien_ban_tai_lieu (
                           ma_tai_lieu, so_phien_ban, loai_nguon,
                           van_ban_goc, van_ban_chuan_hoa, hash_noi_dung
                       ) VALUES (%s, %s, 'csv', %s, %s, %s)""",
                    (
                        document_id,
                        next_version,
                        raw_text,
                        normalized,
                        content_hash,
                    ),
                )
                versions_created += 1

            segment = connection.execute(
                """SELECT ma_doan FROM doan_tham_chieu
                   WHERE ma_phien_ban_tai_lieu = %s AND thu_tu_doan = 0""",
                (version_id,),
            ).fetchone()
            if not segment:
                connection.execute(
                    """INSERT INTO doan_tham_chieu (
                           ma_phien_ban_tai_lieu, loai_phan_doan,
                           thu_tu_doan, noi_dung_goc, noi_dung_chuan_hoa,
                           vi_tri_bat_dau, vi_tri_ket_thuc
                       ) VALUES (%s, 'paragraph', 0, %s, %s, 0, %s)""",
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
    return [
        (segment["ma_doan"], segment["noi_dung_chuan_hoa"])
        for segment in list_pending_reference_segments()
    ]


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
            if save_reference_embedding(segment_id, embedding, only_if_pending=True):
                saved += 1

    return {"total": len(segments), "saved": saved}
