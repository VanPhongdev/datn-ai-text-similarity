"""Điều phối quy trình kiểm tra trùng lặp và chuẩn hóa cấu trúc dữ liệu BE <-> FE."""

import hashlib
import time
from datetime import datetime

from .history_repository import save_check_result
from .access_service import require_standard_user
from .hybrid_matching import combine_similarity_results
from .preprocessing import preprocess_text, split_sentences_with_spans
from .semantic_matching import MODEL_NAME, MODEL_REVISION


DEFAULT_LEXICAL_WEIGHT = 0.5
DEFAULT_FLAG_THRESHOLD = 0.50
DEFAULT_TOP_K = 5


class CheckResultPersistenceError(RuntimeError):
    """Raised when analysis succeeded but saving its history failed."""


def _classify_severity(score: float, flag_threshold: float) -> str:
    if score < flag_threshold:
        return "low"
    high_cutoff = max(flag_threshold + 0.25, 0.75)
    return "high" if score >= high_cutoff else "medium"


def build_corpus_fingerprint(reference_catalog: list[dict]) -> tuple[str, int]:
    """Tạo mã băm và số phiên bản đại diện cho kho tài liệu tham chiếu hiện hành."""
    hasher = hashlib.sha256()
    version_ids = set()
    for item in reference_catalog:
        version_id = item.get("ma_phien_ban_tai_lieu")
        if version_id is not None:
            version_ids.add(int(version_id))
        key = str(item.get("reference_key") or item.get("pair_id") or "")
        content_hash = str(item.get("hash_noi_dung") or "")
        hasher.update(f"{key}:{version_id}:{content_hash}|".encode("utf-8"))

    corpus_version = len(version_ids) if version_ids else len(reference_catalog)
    return hasher.hexdigest(), corpus_version


def build_reference_catalog(
    dataset: list[dict],
    stored_catalog: list[dict],
) -> list[dict]:
    """
    Ghép metadata từ dataset (pair_id, category, reference_text) với
    bản ghi thực tế trong SQLite (ma_doan, ma_phien_ban_tai_lieu, embedding).
    """
    by_key = {row["reference_key"]: row for row in stored_catalog}
    catalog = []
    used_segment_ids: set[int] = set()

    for index, row in enumerate(dataset):
        raw_pair_id = row.get("pair_id")
        pair_id = str(raw_pair_id) if raw_pair_id not in (None, "") else str(index)
        reference_key = f"dataset:{pair_id}"
        stored = by_key.get(reference_key)
        if stored is None:
            continue

        used_segment_ids.add(int(stored["ma_doan"]))
        catalog.append({
            "reference_index": len(catalog),
            "pair_id": pair_id,
            "category": row.get("category", "N/A"),
            "reference_key": reference_key,
            "reference_text": stored["noi_dung_goc"],
            "ma_doan": stored["ma_doan"],
            "ma_phien_ban_tai_lieu": stored["ma_phien_ban_tai_lieu"],
            "ma_tai_lieu": stored["ma_tai_lieu"],
            "hash_noi_dung": stored["hash_noi_dung"],
            "embedding": stored["embedding"],
        })

    # Include manager-added references too. CSV-backed records retain their
    # dataset metadata above; other active/latest embedded segments are mapped
    # by document title and shown as uncategorized reference material.
    for stored in stored_catalog:
        segment_id = int(stored["ma_doan"])
        if segment_id in used_segment_ids:
            continue
        reference_key = str(stored["reference_key"])
        display_title = (
            reference_key[len("manual:") :]
            if reference_key.startswith("manual:")
            else reference_key
        )
        catalog.append({
            "reference_index": len(catalog),
            "pair_id": display_title,
            "category": "manual",
            "reference_key": reference_key,
            "reference_text": stored.get("noi_dung_goc") or stored.get("noi_dung_chuan_hoa", ""),
            "ma_doan": segment_id,
            "ma_phien_ban_tai_lieu": stored["ma_phien_ban_tai_lieu"],
            "ma_tai_lieu": stored["ma_tai_lieu"],
            "hash_noi_dung": stored["hash_noi_dung"],
            "embedding": stored["embedding"],
        })

    return catalog


def run_plagiarism_check(
    input_text: str,
    lexical_matcher,
    semantic_matcher,
    reference_catalog: list[dict],
    source_type: str = "paste",
    file_name: str | None = None,
    lexical_weight: float = DEFAULT_LEXICAL_WEIGHT,
    flag_threshold: float = DEFAULT_FLAG_THRESHOLD,
    top_k: int = DEFAULT_TOP_K,
    persist: bool = True,
    user_id: int | None = None,
) -> dict:
    """
    Thực hiện kiểm tra trùng lặp theo từng câu của văn bản đầu vào,
    tính tỷ lệ trùng lặp tổng thể và lưu lịch sử vào SQLite (nếu persist=True).
    """
    if not isinstance(input_text, str):
        raise TypeError("input_text phải là chuỗi")
    if user_id is not None:
        user_id = require_standard_user(user_id)
    elif persist:
        raise PermissionError("Cần tài khoản người dùng để lưu kết quả kiểm tra.")
    if source_type not in ("paste", "upload"):
        raise ValueError("source_type phải là 'paste' hoặc 'upload'")
    if not 0.0 <= lexical_weight <= 1.0:
        raise ValueError("lexical_weight phải nằm trong khoảng [0, 1]")
    if not 0.0 <= flag_threshold <= 1.0:
        raise ValueError("flag_threshold phải nằm trong khoảng [0, 1]")
    if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k < 1:
        raise ValueError("top_k phải là số nguyên >= 1")
    if not reference_catalog:
        raise ValueError("Kho văn bản tham chiếu hiện đang trống.")

    started = time.perf_counter()
    preprocessing = preprocess_text(input_text)
    normalized_text = preprocessing["normalized_text"]
    if not normalized_text:
        raise ValueError("Văn bản đầu vào đang trống sau khi chuẩn hóa.")

    spans = split_sentences_with_spans(normalized_text)
    if not spans:
        raise ValueError("Không thể tách câu hợp lệ từ văn bản đầu vào.")

    sentence_texts = [span["text"] for span in spans]
    lexical_batches = lexical_matcher.match_many(sentence_texts)
    semantic_batches = semantic_matcher.match_many(sentence_texts)

    input_segments = []
    aggregated_refs: dict[tuple, dict] = {}

    for span, lex_list, sem_list in zip(spans, lexical_batches, semantic_batches, strict=True):
        raw_sem_by_index = {
            item["reference_index"]: float(item["similarity_score"])
            for item in sem_list
        }
        combined_top = combine_similarity_results(
            lex_list,
            sem_list,
            top_k=top_k,
            lexical_weight=lexical_weight,
        )

        enriched_matches = []
        flagged_versions = set()
        for match in combined_top:
            ref_idx = match["reference_index"]
            if not (0 <= ref_idx < len(reference_catalog)):
                continue
            ref_meta = reference_catalog[ref_idx]
            raw_sem = raw_sem_by_index.get(ref_idx, match["semantic_score"])
            is_flagged = 1 if match["similarity_score"] >= flag_threshold else 0

            enriched = {
                "reference_index": ref_idx,
                "ma_doan": ref_meta.get("ma_doan"),
                "ma_phien_ban_tai_lieu": ref_meta.get("ma_phien_ban_tai_lieu"),
                "reference_key": ref_meta.get("reference_key", f"ref:{ref_idx}"),
                "pair_id": ref_meta.get("pair_id", str(ref_idx)),
                "category": ref_meta.get("category", "N/A"),
                "reference_text": ref_meta["reference_text"],
                "lexical_score": float(match["lexical_score"]),
                "raw_semantic_score": raw_sem,
                "semantic_score": float(match["semantic_score"]),
                "similarity_score": float(match["similarity_score"]),
                "similarity_percentage": float(match["similarity_percentage"]),
                "dang_chu_y": is_flagged,
            }
            enriched_matches.append(enriched)

            agg_key = (
                enriched["ma_phien_ban_tai_lieu"]
                if enriched["ma_phien_ban_tai_lieu"] is not None
                else enriched["reference_index"],
            )
            existing = aggregated_refs.get(agg_key)
            if existing is None:
                aggregated_refs[agg_key] = {
                    "ma_phien_ban_tai_lieu": enriched["ma_phien_ban_tai_lieu"],
                    "reference_key": enriched["reference_key"],
                    "pair_id": enriched["pair_id"],
                    "category": enriched["category"],
                    "reference_text": enriched["reference_text"],
                    "diem_tu_vung_cao_nhat": enriched["lexical_score"],
                    "diem_ngu_nghia_cao_nhat": enriched["semantic_score"],
                    "diem_tong_hop_cao_nhat": enriched["similarity_score"],
                    "similarity_percentage": enriched["similarity_percentage"],
                    "so_doan_dang_chu_y": is_flagged,
                }
            else:
                existing["diem_tu_vung_cao_nhat"] = max(
                    existing["diem_tu_vung_cao_nhat"], enriched["lexical_score"]
                )
                existing["diem_ngu_nghia_cao_nhat"] = max(
                    existing["diem_ngu_nghia_cao_nhat"], enriched["semantic_score"]
                )
                if enriched["similarity_score"] > existing["diem_tong_hop_cao_nhat"]:
                    existing["diem_tong_hop_cao_nhat"] = enriched["similarity_score"]
                    existing["similarity_percentage"] = enriched["similarity_percentage"]
                if is_flagged and agg_key not in flagged_versions:
                    existing["so_doan_dang_chu_y"] += 1
            if is_flagged:
                flagged_versions.add(agg_key)

        if enriched_matches:
            best = enriched_matches[0]
            best_lex = best["lexical_score"]
            best_raw_sem = best["raw_semantic_score"]
            best_clipped_sem = best["semantic_score"]
            best_combined = best["similarity_score"]
            best_ref_seg_id = best["ma_doan"]
        else:
            best_lex = 0.0
            best_raw_sem = 0.0
            best_clipped_sem = 0.0
            best_combined = 0.0
            best_ref_seg_id = None

        seg_flagged = 1 if best_combined >= flag_threshold else 0
        input_segments.append({
            "thu_tu_doan": span["sentence_index"],
            "noi_dung_goc": span["text"],
            "noi_dung_chuan_hoa": span["text"],
            "vi_tri_bat_dau": span["vi_tri_bat_dau"],
            "vi_tri_ket_thuc": span["vi_tri_ket_thuc"],
            "do_dai_tinh_overall": span["word_count"],
            "diem_tu_vung_tot_nhat": best_lex,
            "diem_ngu_nghia_cosine_tot_nhat": best_raw_sem,
            "diem_ngu_nghia_sau_cat_tot_nhat": best_clipped_sem,
            "diem_tong_hop_tot_nhat": best_combined,
            "similarity_percentage": round(best_combined * 100, 2),
            "ma_doan_tham_chieu_tot_nhat": best_ref_seg_id,
            "dang_chu_y": seg_flagged,
            "severity": _classify_severity(best_combined, flag_threshold),
            "matches": enriched_matches,
        })

    sorted_refs = sorted(
        aggregated_refs.values(),
        key=lambda item: (item["diem_tong_hop_cao_nhat"], item["so_doan_dang_chu_y"]),
        reverse=True,
    )[:top_k]
    for rank, ref in enumerate(sorted_refs, start=1):
        ref["thu_hang"] = rank

    total_length = sum(seg["do_dai_tinh_overall"] for seg in input_segments)
    flagged_length = sum(
        seg["do_dai_tinh_overall"] for seg in input_segments if seg["dang_chu_y"] == 1
    )
    flagged_sentences = sum(1 for seg in input_segments if seg["dang_chu_y"] == 1)

    overall_overlap_pct = (
        round((flagged_length / total_length) * 100, 2) if total_length > 0 else 0.0
    )
    weighted_avg_pct = (
        round(
            sum(
                seg["do_dai_tinh_overall"] * seg["diem_tong_hop_tot_nhat"]
                for seg in input_segments
            )
            / total_length
            * 100,
            2,
        )
        if total_length > 0
        else 0.0
    )
    max_combined_pct = round(
        max(seg["diem_tong_hop_tot_nhat"] for seg in input_segments) * 100,
        2,
    )

    elapsed_ms = max(1, int((time.perf_counter() - started) * 1000))
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    corpus_hash, corpus_version = build_corpus_fingerprint(reference_catalog)

    result = {
        "ma_lan_kiem_tra": None,
        "summary": {
            "ma_lan_kiem_tra": None,
            "ngay_tao": now_str,
            "ngay_hoan_thanh": now_str,
            "thoi_gian_xu_ly_ms": elapsed_ms,
            "trang_thai": "success",
            "thong_bao_loi": None,
            "loai_nguon_dau_vao": source_type,
            "ten_tap_tin_dau_vao": file_name,
            "van_ban_goc_dau_vao": input_text,
            "van_ban_chuan_hoa_dau_vao": normalized_text,
            "so_cau_dau_vao": len(input_segments),
            "so_cau_dang_chu_y": flagged_sentences,
            "tong_do_dai_dau_vao": total_length,
            "tong_do_dai_danh_dau": flagged_length,
            "diem_tong_the": overall_overlap_pct,
            "diem_trung_binh_ket_hop": weighted_avg_pct,
            "diem_ket_hop_cao_nhat": max_combined_pct,
            "hash_kho_tham_chieu": corpus_hash,
            "so_phien_ban_kho": corpus_version,
        },
        "config": {
            "alpha": float(lexical_weight),
            "lexical_weight": float(lexical_weight),
            "nguong_danh_dau": float(flag_threshold),
            "top_k": int(top_k),
            "phuong_phap_tu_vung": "tfidf",
            "phien_ban_phuong_phap_tu_vung": "1.0",
            "ten_mo_hinh_ngu_nghia": MODEL_NAME,
            "phien_ban_mo_hinh_ngu_nghia": MODEL_REVISION,
            "phien_ban_tien_xu_ly": "1.0",
            "phien_ban_phan_doan": "1.0",
            "phien_ban_cong_thuc_diem": "1.0",
            "don_vi_do_dai_overall": "word",
            "phuong_phap_tong_hop_diem": "flagged_length_ratio",
            "cau_hinh_nguong": {
                "flag_threshold": float(flag_threshold),
                "high_cutoff": max(float(flag_threshold) + 0.25, 0.75),
            },
            "tham_so_thuat_toan": {
                "alpha": float(lexical_weight),
                "semantic_weight": round(1.0 - float(lexical_weight), 4),
                "top_k": int(top_k),
            },
        },
        "preprocessing": preprocessing,
        "input_segments": input_segments,
        "top_references": sorted_refs,
    }

    if persist:
        try:
            check_id = save_check_result(result, user_id=user_id, comparisons=aggregated_refs.values())
        except Exception as error:
            raise CheckResultPersistenceError(
                "Phân tích đã hoàn tất nhưng không thể lưu kết quả vào lịch sử."
            ) from error
        result["ma_lan_kiem_tra"] = check_id
        result["summary"]["ma_lan_kiem_tra"] = check_id

    return result
