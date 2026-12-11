"""Lưu trữ và truy vấn lịch sử các lần kiểm tra trùng lặp trong PostgreSQL."""

import json
from datetime import datetime

from plagiarism_checker.db.database import managed_connection, insert_id
from plagiarism_checker.matching.hybrid_matching import classify_sentence_severity
from plagiarism_checker.nlp.preprocessing import preprocess_text


def _format_pair_id(reference_key: str) -> str:
    if reference_key.startswith("dataset:"):
        return reference_key[len("dataset:"):]
    if reference_key.startswith("manual:"):
        return reference_key[len("manual:"):]
    return reference_key


def save_check_result(result: dict, user_id: int, *, comparisons=None) -> int:
    """Lưu kết quả một lần kiểm tra cùng cấu hình, đoạn đầu vào và đối chiếu."""

    summary = result["summary"]
    config = result["config"]
    segments = result["input_segments"]
    references = result["top_references"] if comparisons is None else comparisons

    with managed_connection(write=True) as connection:
        owner_id = int(user_id)
        completed_at = summary.get("ngay_hoan_thanh") or datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        )

        check_id = insert_id(connection, "ma_lan_kiem_tra",
            """
            INSERT INTO lan_kiem_tra (
                ma_nguoi_dung,
                ngay_hoan_thanh,
                thoi_gian_xu_ly_ms,
                trang_thai,
                thong_bao_loi,
                loai_nguon_dau_vao,
                ten_tap_tin_dau_vao,
                van_ban_goc_dau_vao,
                van_ban_chuan_hoa_dau_vao,
                so_cau_dau_vao,
                tong_do_dai_dau_vao,
                tong_do_dai_danh_dau,
                diem_tong_the,
                hash_kho_tham_chieu,
                so_phien_ban_kho
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                owner_id,
                completed_at,
                summary["thoi_gian_xu_ly_ms"],
                summary["trang_thai"],
                summary.get("thong_bao_loi"),
                summary["loai_nguon_dau_vao"],
                summary.get("ten_tap_tin_dau_vao"),
                summary["van_ban_goc_dau_vao"],
                summary["van_ban_chuan_hoa_dau_vao"],
                summary["so_cau_dau_vao"],
                summary["tong_do_dai_dau_vao"],
                summary["tong_do_dai_danh_dau"],
                summary["diem_tong_the"],
                summary["hash_kho_tham_chieu"],
                summary["so_phien_ban_kho"],
            ),
        )

        run_meta = {
            "top_k": config["top_k"],
            "so_cau_dang_chu_y": summary["so_cau_dang_chu_y"],
            "diem_trung_binh_ket_hop": summary["diem_trung_binh_ket_hop"],
            "diem_ket_hop_cao_nhat": summary["diem_ket_hop_cao_nhat"],
        }

        connection.execute(
            """
            INSERT INTO cau_hinh_lan_kiem_tra (
                ma_lan_kiem_tra,
                phuong_phap_tu_vung,
                phien_ban_phuong_phap_tu_vung,
                ten_mo_hinh_ngu_nghia,
                phien_ban_mo_hinh_ngu_nghia,
                phien_ban_tien_xu_ly,
                phien_ban_phan_doan,
                phien_ban_cong_thuc_diem,
                alpha,
                nguong_danh_dau,
                don_vi_do_dai_overall,
                phuong_phap_tong_hop_diem,
                cau_hinh_nguong_json,
                tham_so_thuat_toan_json,
                cau_hinh_chay_json
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                check_id,
                config["phuong_phap_tu_vung"],
                config["phien_ban_phuong_phap_tu_vung"],
                config["ten_mo_hinh_ngu_nghia"],
                config["phien_ban_mo_hinh_ngu_nghia"],
                config["phien_ban_tien_xu_ly"],
                config["phien_ban_phan_doan"],
                config["phien_ban_cong_thuc_diem"],
                config["alpha"],
                config["nguong_danh_dau"],
                config["don_vi_do_dai_overall"],
                config["phuong_phap_tong_hop_diem"],
                json.dumps(config["cau_hinh_nguong"], ensure_ascii=False),
                json.dumps(config["tham_so_thuat_toan"], ensure_ascii=False),
                json.dumps(run_meta, ensure_ascii=False),
            ),
        )

        input_segment_ids_by_order: dict[int, int] = {}
        for segment in segments:
            segment_id = insert_id(connection, "ma_doan_dau_vao",
                """
                INSERT INTO doan_dau_vao (
                    ma_lan_kiem_tra,
                    loai_phan_doan,
                    thu_tu_doan,
                    noi_dung_goc,
                    noi_dung_chuan_hoa,
                    vi_tri_bat_dau,
                    vi_tri_ket_thuc,
                    do_dai_tinh_overall,
                    diem_tu_vung_tot_nhat,
                    diem_ngu_nghia_cosine_tot_nhat,
                    diem_ngu_nghia_sau_cat_tot_nhat,
                    diem_tong_hop_tot_nhat,
                    ma_doan_tham_chieu_tot_nhat,
                    dang_chu_y
                ) VALUES (%s, 'sentence', %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    check_id,
                    segment["thu_tu_doan"],
                    segment["noi_dung_goc"],
                    segment["noi_dung_chuan_hoa"],
                    segment["vi_tri_bat_dau"],
                    segment["vi_tri_ket_thuc"],
                    segment["do_dai_tinh_overall"],
                    segment["diem_tu_vung_tot_nhat"],
                    segment["diem_ngu_nghia_cosine_tot_nhat"],
                    segment["diem_ngu_nghia_sau_cat_tot_nhat"],
                    segment["diem_tong_hop_tot_nhat"],
                    segment.get("ma_doan_tham_chieu_tot_nhat"),
                    segment["dang_chu_y"],
                ),
            )
            input_segment_ids_by_order[segment["thu_tu_doan"]] = segment_id

        comparison_ids_by_version: dict[int, int] = {}
        for ref in references:
            version_id = ref.get("ma_phien_ban_tai_lieu")
            if version_id is None:
                continue
            comparison_id = insert_id(connection, "ma_ket_qua_so_sanh",
                """
                INSERT INTO ket_qua_so_sanh (
                    ma_lan_kiem_tra,
                    ma_phien_ban_tai_lieu,
                    diem_tu_vung_cao_nhat,
                    diem_ngu_nghia_cao_nhat,
                    diem_tong_hop_cao_nhat,
                    so_doan_dang_chu_y,
                    thu_hang
                ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    check_id,
                    version_id,
                    ref["diem_tu_vung_cao_nhat"],
                    ref["diem_ngu_nghia_cao_nhat"],
                    ref["diem_tong_hop_cao_nhat"],
                    ref["so_doan_dang_chu_y"],
                    ref.get("thu_hang"),
                ),
            )
            comparison_ids_by_version[version_id] = comparison_id

        for segment in segments:
            input_seg_id = input_segment_ids_by_order[segment["thu_tu_doan"]]
            for match in segment["matches"]:
                version_id = match.get("ma_phien_ban_tai_lieu")
                ref_seg_id = match.get("ma_doan")
                if version_id is None or ref_seg_id is None:
                    continue

                comp_id = comparison_ids_by_version.get(version_id)
                if comp_id is None:
                    comparison_id = insert_id(connection, "ma_ket_qua_so_sanh",
                        """
                        INSERT INTO ket_qua_so_sanh (
                            ma_lan_kiem_tra,
                            ma_phien_ban_tai_lieu,
                            diem_tu_vung_cao_nhat,
                            diem_ngu_nghia_cao_nhat,
                            diem_tong_hop_cao_nhat,
                            so_doan_dang_chu_y,
                            thu_hang
                        ) VALUES (%s, %s, %s, %s, %s, %s, NULL)
                        """,
                        (
                            check_id,
                            version_id,
                            match["lexical_score"],
                            match["semantic_score"],
                            match["similarity_score"],
                            match["dang_chu_y"],
                        ),
                    )
                    comp_id = comparison_id
                    comparison_ids_by_version[version_id] = comp_id

                connection.execute(
                    """
                    INSERT INTO doan_tuong_dong (
                        ma_ket_qua_so_sanh,
                        ma_doan_dau_vao,
                        ma_doan_tham_chieu,
                        diem_tu_vung,
                        diem_ngu_nghia_cosine,
                        diem_ngu_nghia_sau_cat,
                        diem_tong_hop,
                        dang_chu_y
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        comp_id,
                        input_seg_id,
                        ref_seg_id,
                        match["lexical_score"],
                        match["raw_semantic_score"],
                        match["semantic_score"],
                        match["similarity_score"],
                        match["dang_chu_y"],
                    ),
                )

    return check_id


def _history_filters(search_query, source_type, status, min_score, max_score, user_id):
    clauses = ["1 = 1"]
    params: list = []
    if user_id is not None:
        clauses.append("lkt.ma_nguoi_dung = %s")
        params.append(int(user_id))

    cleaned_query = search_query.strip()
    if cleaned_query:
        like_pattern = f"%{cleaned_query}%"
        clauses.append(
            """(
                CAST(lkt.ma_lan_kiem_tra AS TEXT) COLLATE \"C\" ILIKE %s ESCAPE ''
                OR lkt.van_ban_goc_dau_vao COLLATE \"C\" ILIKE %s ESCAPE ''
                OR COALESCE(lkt.ten_tap_tin_dau_vao, '') COLLATE \"C\" ILIKE %s ESCAPE ''
            )"""
        )
        params.extend([like_pattern, like_pattern, like_pattern])

    if source_type in ("paste", "upload"):
        clauses.append("lkt.loai_nguon_dau_vao = %s")
        params.append(source_type)

    if status in ("pending", "success", "failed"):
        clauses.append("lkt.trang_thai = %s")
        params.append(status)

    clauses.append(
        "(lkt.diem_tong_the IS NULL OR (lkt.diem_tong_the >= %s AND lkt.diem_tong_the <= %s))"
    )
    params.extend([float(min_score), float(max_score)])
    return " AND ".join(clauses), params


def list_check_history(
    search_query: str = "",
    source_type: str = "all",
    status: str = "all",
    min_score: float = 0.0,
    max_score: float = 100.0,
    limit: int | None = 200,
    user_id: int | None = None,
    *,
    offset: int = 0,
) -> list[dict]:
    """Truy vấn danh sách các lần kiểm tra đã lưu kèm bộ lọc."""
    filters, params = _history_filters(search_query, source_type, status, min_score, max_score, user_id)

    sql = f"""
        SELECT
            lkt.ma_lan_kiem_tra,
            lkt.ngay_tao,
            lkt.ngay_hoan_thanh,
            lkt.thoi_gian_xu_ly_ms,
            lkt.trang_thai,
            lkt.thong_bao_loi,
            lkt.loai_nguon_dau_vao,
            lkt.ten_tap_tin_dau_vao,
            lkt.van_ban_goc_dau_vao,
            lkt.so_cau_dau_vao,
            lkt.tong_do_dai_dau_vao,
            lkt.tong_do_dai_danh_dau,
            lkt.diem_tong_the,
            ch.alpha,
            ch.nguong_danh_dau,
            ch.cau_hinh_chay_json,
            (
                SELECT COUNT(*)
                FROM ket_qua_so_sanh kq
                WHERE kq.ma_lan_kiem_tra = lkt.ma_lan_kiem_tra
            ) AS so_tai_lieu_khop
        FROM lan_kiem_tra lkt
        LEFT JOIN cau_hinh_lan_kiem_tra ch
            ON ch.ma_lan_kiem_tra = lkt.ma_lan_kiem_tra
        WHERE {filters}
        ORDER BY lkt.ma_lan_kiem_tra DESC
        LIMIT %s OFFSET %s
    """

    with managed_connection() as connection:
        rows = connection.execute(sql, (*params, limit, offset)).fetchall()

    records = []
    for row in rows:
        run_meta = {}
        if row[15]:
            try:
                run_meta = json.loads(row[15])
            except json.JSONDecodeError:
                run_meta = {}

        records.append({
            "ma_lan_kiem_tra": row[0],
            "ngay_tao": row[1],
            "ngay_hoan_thanh": row[2],
            "thoi_gian_xu_ly_ms": row[3],
            "trang_thai": row[4],
            "thong_bao_loi": row[5],
            "loai_nguon_dau_vao": row[6],
            "ten_tap_tin_dau_vao": row[7],
            "van_ban_goc_dau_vao": row[8],
            "so_cau_dau_vao": row[9] or 0,
            "tong_do_dai_dau_vao": row[10] or 0,
            "tong_do_dai_danh_dau": row[11] or 0,
            "diem_tong_the": float(row[12]) if row[12] is not None else 0.0,
            "alpha": float(row[13]) if row[13] is not None else 0.5,
            "nguong_danh_dau": float(row[14]) if row[14] is not None else 0.5,
            "so_cau_dang_chu_y": int(run_meta.get("so_cau_dang_chu_y", 0)),
            "diem_trung_binh_ket_hop": float(
                run_meta.get("diem_trung_binh_ket_hop", 0.0)
            ),
            "diem_ket_hop_cao_nhat": float(
                run_meta.get("diem_ket_hop_cao_nhat", 0.0)
            ),
            "top_k": int(run_meta.get("top_k", 5)),
            "so_tai_lieu_khop": int(row[16] or 0),
        })

    return records


def get_check_overview(user_id: int, search_query: str, source_type: str,
                       min_score: float, max_score: float, *, include_trend: bool) -> dict:
    filters, params = _history_filters(search_query, source_type, "all", min_score, max_score, user_id)
    with managed_connection() as connection:
        count, average, latest = connection.execute(
            f"""WITH filtered AS (
                    SELECT ma_lan_kiem_tra, COALESCE(diem_tong_the, 0) AS score,
                           COALESCE(ngay_hoan_thanh, ngay_tao) AS checked_at
                    FROM lan_kiem_tra AS lkt WHERE {filters}
                )
                SELECT COUNT(*), AVG(score),
                       (SELECT checked_at FROM filtered ORDER BY ma_lan_kiem_tra DESC LIMIT 1)
                FROM filtered""",
            params,
        ).fetchone()
        trend = []
        if include_trend:
            rows = connection.execute(
                f"""SELECT COALESCE(ngay_hoan_thanh, ngay_tao) AS checked_at,
                           COALESCE(diem_tong_the, 0)
                    FROM lan_kiem_tra AS lkt WHERE {filters} AND trang_thai = 'success'
                    ORDER BY checked_at, ma_lan_kiem_tra DESC""",
                params,
            ).fetchall()
            trend = [{"label": label, "value": value} for label, value in rows]
    return {"count": count, "average": average, "latest": latest, "trend": trend}


def get_latest_check_id(user_id: int | None = None) -> int | None:
    """Lấy mã lần kiểm tra gần nhất trong cơ sở dữ liệu."""
    with managed_connection() as connection:
        if user_id is None:
            row = connection.execute(
                "SELECT ma_lan_kiem_tra FROM lan_kiem_tra ORDER BY ma_lan_kiem_tra DESC LIMIT 1"
            ).fetchone()
        else:
            row = connection.execute(
                "SELECT ma_lan_kiem_tra FROM lan_kiem_tra WHERE ma_nguoi_dung = %s ORDER BY ma_lan_kiem_tra DESC LIMIT 1",
                (int(user_id),),
            ).fetchone()
    return int(row[0]) if row else None


def get_check_detail(
    ma_lan_kiem_tra: int,
    metadata_by_key: dict[str, dict] | None = None,
    user_id: int | None = None,
) -> dict | None:
    """Khôi phục toàn bộ cấu trúc kết quả của một lần kiểm tra."""
    metadata_by_key = metadata_by_key or {}

    with managed_connection() as connection:
        header = connection.execute(
            """
            SELECT
                ma_lan_kiem_tra,
                ngay_tao,
                ngay_hoan_thanh,
                thoi_gian_xu_ly_ms,
                trang_thai,
                thong_bao_loi,
                loai_nguon_dau_vao,
                ten_tap_tin_dau_vao,
                van_ban_goc_dau_vao,
                van_ban_chuan_hoa_dau_vao,
                so_cau_dau_vao,
                tong_do_dai_dau_vao,
                tong_do_dai_danh_dau,
                diem_tong_the,
                hash_kho_tham_chieu,
                so_phien_ban_kho
            FROM lan_kiem_tra
            WHERE ma_lan_kiem_tra = %s
                AND (%s IS NULL OR ma_nguoi_dung = %s)
            """,
            (ma_lan_kiem_tra, user_id, user_id),
        ).fetchone()
        if not header:
            return None

        cfg_row = connection.execute(
            """
            SELECT
                phuong_phap_tu_vung,
                phien_ban_phuong_phap_tu_vung,
                ten_mo_hinh_ngu_nghia,
                phien_ban_mo_hinh_ngu_nghia,
                phien_ban_tien_xu_ly,
                phien_ban_phan_doan,
                phien_ban_cong_thuc_diem,
                alpha,
                nguong_danh_dau,
                don_vi_do_dai_overall,
                phuong_phap_tong_hop_diem,
                cau_hinh_nguong_json,
                tham_so_thuat_toan_json,
                cau_hinh_chay_json
            FROM cau_hinh_lan_kiem_tra
            WHERE ma_lan_kiem_tra = %s
            """,
            (ma_lan_kiem_tra,),
        ).fetchone()

        seg_rows = connection.execute(
            """
            SELECT
                ma_doan_dau_vao,
                thu_tu_doan,
                noi_dung_goc,
                noi_dung_chuan_hoa,
                vi_tri_bat_dau,
                vi_tri_ket_thuc,
                do_dai_tinh_overall,
                diem_tu_vung_tot_nhat,
                diem_ngu_nghia_cosine_tot_nhat,
                diem_ngu_nghia_sau_cat_tot_nhat,
                diem_tong_hop_tot_nhat,
                ma_doan_tham_chieu_tot_nhat,
                dang_chu_y
            FROM doan_dau_vao
            WHERE ma_lan_kiem_tra = %s
            ORDER BY thu_tu_doan ASC
            """,
            (ma_lan_kiem_tra,),
        ).fetchall()

        match_rows = connection.execute(
            """
            SELECT
                dtd.ma_doan_dau_vao,
                dtd.ma_doan_tham_chieu,
                dtd.diem_tu_vung,
                dtd.diem_ngu_nghia_cosine,
                dtd.diem_ngu_nghia_sau_cat,
                dtd.diem_tong_hop,
                dtd.dang_chu_y,
                dt.noi_dung_goc,
                pbt.ma_phien_ban_tai_lieu,
                tlt.tieu_de
            FROM doan_tuong_dong dtd
            JOIN ket_qua_so_sanh kq
                ON dtd.ma_ket_qua_so_sanh = kq.ma_ket_qua_so_sanh
            JOIN doan_tham_chieu dt
                ON dtd.ma_doan_tham_chieu = dt.ma_doan
            JOIN phien_ban_tai_lieu pbt
                ON dt.ma_phien_ban_tai_lieu = pbt.ma_phien_ban_tai_lieu
            JOIN tai_lieu_tham_chieu tlt
                ON pbt.ma_tai_lieu = tlt.ma_tai_lieu
            WHERE kq.ma_lan_kiem_tra = %s
            ORDER BY dtd.diem_tong_hop DESC, kq.ma_ket_qua_so_sanh, dtd.ma_doan_tuong_dong
            """,
            (ma_lan_kiem_tra,),
        ).fetchall()

        ref_rows = connection.execute(
            """
            SELECT
                kq.ma_phien_ban_tai_lieu,
                kq.diem_tu_vung_cao_nhat,
                kq.diem_ngu_nghia_cao_nhat,
                kq.diem_tong_hop_cao_nhat,
                kq.so_doan_dang_chu_y,
                kq.thu_hang,
                tlt.tieu_de,
                pbt.van_ban_goc
            FROM ket_qua_so_sanh kq
            JOIN phien_ban_tai_lieu pbt
                ON kq.ma_phien_ban_tai_lieu = pbt.ma_phien_ban_tai_lieu
            JOIN tai_lieu_tham_chieu tlt
                ON pbt.ma_tai_lieu = tlt.ma_tai_lieu
            WHERE kq.ma_lan_kiem_tra = %s
              AND kq.thu_hang IS NOT NULL
            ORDER BY kq.thu_hang ASC
            """,
            (ma_lan_kiem_tra,),
        ).fetchall()

    run_meta = json.loads(cfg_row[13]) if cfg_row and cfg_row[13] else {}
    alpha = float(cfg_row[7]) if cfg_row else 0.5
    flag_threshold = float(cfg_row[8]) if cfg_row else 0.5

    matches_by_input_id: dict[int, list[dict]] = {}
    for m_row in match_rows:
        reference_key = m_row[9]
        pair_id = _format_pair_id(reference_key)
        meta = metadata_by_key.get(reference_key, {})
        score = float(m_row[5])
        matches_by_input_id.setdefault(m_row[0], []).append({
            "ma_doan": m_row[1],
            "ma_phien_ban_tai_lieu": m_row[8],
            "reference_key": reference_key,
            "pair_id": meta.get("pair_id", pair_id),
            "category": meta.get("category", "manual" if reference_key.startswith("manual:") else "N/A"),
            "reference_text": m_row[7],
            "lexical_score": float(m_row[2] or 0.0),
            "raw_semantic_score": float(m_row[3] or 0.0),
            "semantic_score": float(m_row[4] or 0.0),
            "similarity_score": score,
            "similarity_percentage": round(score * 100, 2),
            "dang_chu_y": int(m_row[6]),
        })

    input_segments = []
    for seg in seg_rows:
        best_score = float(seg[10] or 0.0)
        input_segments.append({
            "ma_doan_dau_vao": seg[0],
            "thu_tu_doan": seg[1],
            "noi_dung_goc": seg[2],
            "noi_dung_chuan_hoa": seg[3],
            "vi_tri_bat_dau": seg[4],
            "vi_tri_ket_thuc": seg[5],
            "do_dai_tinh_overall": seg[6],
            "diem_tu_vung_tot_nhat": float(seg[7] or 0.0),
            "diem_ngu_nghia_cosine_tot_nhat": float(seg[8] or 0.0),
            "diem_ngu_nghia_sau_cat_tot_nhat": float(seg[9] or 0.0),
            "diem_tong_hop_tot_nhat": best_score,
            "similarity_percentage": round(best_score * 100, 2),
            "ma_doan_tham_chieu_tot_nhat": seg[11],
            "dang_chu_y": int(seg[12]),
            "severity": classify_sentence_severity(best_score, flag_threshold),
            "matches": matches_by_input_id.get(seg[0], []),
        })

    top_references = []
    for ref in ref_rows:
        reference_key = ref[6]
        pair_id = _format_pair_id(reference_key)
        meta = metadata_by_key.get(reference_key, {})
        combined_score = float(ref[3] or 0.0)
        top_references.append({
            "ma_phien_ban_tai_lieu": ref[0],
            "reference_key": reference_key,
            "pair_id": meta.get("pair_id", pair_id),
            "category": meta.get("category", "manual" if reference_key.startswith("manual:") else "N/A"),
            "reference_text": ref[7],
            "diem_tu_vung_cao_nhat": float(ref[1] or 0.0),
            "diem_ngu_nghia_cao_nhat": float(ref[2] or 0.0),
            "diem_tong_hop_cao_nhat": combined_score,
            "similarity_percentage": round(combined_score * 100, 2),
            "so_doan_dang_chu_y": int(ref[4] or 0),
            "thu_hang": int(ref[5]),
        })

    normalized_text = header[9] or ""
    preprocessing = preprocess_text(normalized_text)
    preprocessing["original_text"] = header[8]

    flagged_count = sum(1 for seg in input_segments if seg["dang_chu_y"] == 1)
    total_len = header[11] or 0
    weighted_avg = (
        round(
            sum(
                s["do_dai_tinh_overall"] * s["diem_tong_hop_tot_nhat"]
                for s in input_segments
            )
            / total_len
            * 100,
            2,
        )
        if total_len > 0 and input_segments
        else float(run_meta.get("diem_trung_binh_ket_hop", 0.0))
    )
    max_combined = (
        round(max(s["diem_tong_hop_tot_nhat"] for s in input_segments) * 100, 2)
        if input_segments
        else float(run_meta.get("diem_ket_hop_cao_nhat", 0.0))
    )

    return {
        "ma_lan_kiem_tra": header[0],
        "summary": {
            "ma_lan_kiem_tra": header[0],
            "ngay_tao": header[1],
            "ngay_hoan_thanh": header[2],
            "thoi_gian_xu_ly_ms": header[3] or 0,
            "trang_thai": header[4],
            "thong_bao_loi": header[5],
            "loai_nguon_dau_vao": header[6],
            "ten_tap_tin_dau_vao": header[7],
            "van_ban_goc_dau_vao": header[8],
            "van_ban_chuan_hoa_dau_vao": normalized_text,
            "so_cau_dau_vao": header[10] or len(input_segments),
            "so_cau_dang_chu_y": int(run_meta.get("so_cau_dang_chu_y", flagged_count)),
            "tong_do_dai_dau_vao": total_len,
            "tong_do_dai_danh_dau": header[12] or 0,
            "diem_tong_the": float(header[13]) if header[13] is not None else 0.0,
            "diem_trung_binh_ket_hop": weighted_avg,
            "diem_ket_hop_cao_nhat": max_combined,
            "hash_kho_tham_chieu": header[14],
            "so_phien_ban_kho": header[15],
        },
        "config": {
            "alpha": alpha,
            "lexical_weight": alpha,
            "nguong_danh_dau": flag_threshold,
            "top_k": int(run_meta.get("top_k", 5)),
            "phuong_phap_tu_vung": cfg_row[0] if cfg_row else "tfidf",
            "phien_ban_phuong_phap_tu_vung": cfg_row[1] if cfg_row else "1.0",
            "ten_mo_hinh_ngu_nghia": cfg_row[2] if cfg_row else "",
            "phien_ban_mo_hinh_ngu_nghia": cfg_row[3] if cfg_row else "",
            "phien_ban_tien_xu_ly": cfg_row[4] if cfg_row else "1.0",
            "phien_ban_phan_doan": cfg_row[5] if cfg_row else "1.0",
            "phien_ban_cong_thuc_diem": cfg_row[6] if cfg_row else "1.0",
            "don_vi_do_dai_overall": cfg_row[9] if cfg_row else "word",
            "phuong_phap_tong_hop_diem": (
                cfg_row[10] if cfg_row else "flagged_length_ratio"
            ),
            "cau_hinh_nguong": (
                json.loads(cfg_row[11]) if cfg_row and cfg_row[11] else {}
            ),
            "tham_so_thuat_toan": (
                json.loads(cfg_row[12]) if cfg_row and cfg_row[12] else {}
            ),
        },
        "preprocessing": preprocessing,
        "input_segments": input_segments,
        "top_references": top_references,
    }


def delete_check_record(ma_lan_kiem_tra: int, user_id: int | None = None) -> bool:
    """Xóa một lần kiểm tra khỏi lịch sử (tự động cascade các bảng con)."""
    with managed_connection(write=True) as connection:
        if user_id is None:
            cursor = connection.execute(
                "DELETE FROM lan_kiem_tra WHERE ma_lan_kiem_tra = %s",
                (ma_lan_kiem_tra,),
            )
        else:
            cursor = connection.execute(
                "DELETE FROM lan_kiem_tra WHERE ma_lan_kiem_tra = %s AND ma_nguoi_dung = %s",
                (ma_lan_kiem_tra, int(user_id)),
            )
        return cursor.rowcount > 0
