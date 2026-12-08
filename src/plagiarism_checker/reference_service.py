"""Authorized business operations for the reference-document corpus."""

import hashlib

from . import reference_repository as repository
from .database import managed_connection
from .preprocessing import normalize_text
from .semantic_matching import (
    EMBEDDING_DIMENSION,
    MODEL_NAME,
    MODEL_REVISION,
    SentenceBertMatcher,
)
from .semantic_storage import VECTOR_FORMAT, vector_to_blob


class ReferenceServiceError(ValueError):
    pass


class ReferencePermissionError(PermissionError):
    pass


def can_manage_reference_corpus(user_id: int) -> bool:
    """Read the persisted account status/role; never trust a caller-supplied role."""
    try:
        user_id = int(user_id)
    except (TypeError, ValueError):
        return False
    if user_id <= 0:
        return False
    with managed_connection() as connection:
        user = connection.execute(
            "SELECT vai_tro, trang_thai FROM nguoi_dung WHERE ma_nguoi_dung = ?",
            (user_id,),
        ).fetchone()
    if not user or user[1] != "active":
        return False
    return user[0] == "admin"


def _require_admin(user_id: int) -> int:
    try:
        user_id = int(user_id)
    except (TypeError, ValueError) as error:
        raise ReferencePermissionError("Cần tài khoản đang đăng nhập có quyền quản lý kho.") from error
    if not can_manage_reference_corpus(user_id):
        raise ReferencePermissionError("Tài khoản không có quyền quản lý kho tài liệu.")
    return user_id


def _validate_content(content: str) -> tuple[str, str]:
    if not isinstance(content, str):
        raise ReferenceServiceError("Nội dung tài liệu phải là văn bản.")
    normalized = normalize_text(content)
    if not normalized:
        raise ReferenceServiceError("Nội dung tài liệu không được để trống.")
    return content, normalized


def _validate_optional_text(value: str | None, field: str, max_length: int) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ReferenceServiceError(f"{field} phải là văn bản.")
    value = value.strip()
    if len(value) > max_length:
        raise ReferenceServiceError(f"{field} vượt quá {max_length} ký tự.")
    return value or None


def _embedding_blobs(texts: list[str], embedder=None) -> list[bytes]:
    if embedder is None:
        embedder = SentenceBertMatcher()
    encode = getattr(embedder, "encode", None)
    encoded = encode(texts) if callable(encode) else embedder(texts)
    try:
        if len(encoded) != len(texts):
            raise ReferenceServiceError("Model trả về số embedding không khớp nội dung.")
        return [vector_to_blob(encoded[index]) for index in range(len(texts))]
    except (TypeError, ValueError, IndexError) as error:
        if isinstance(error, ReferenceServiceError):
            raise
        raise ReferenceServiceError("Không thể tạo embedding hợp lệ cho tài liệu.") from error


def _hash(normalized_text: str) -> str:
    return hashlib.sha256(normalized_text.encode("utf-8")).hexdigest()


def add_reference_document(
    title: str,
    content: str,
    acting_user_id: int,
    description: str | None = None,
    version_note: str | None = None,
    source_filename: str | None = None,
    embedder=None,
    source_type: str = "manual",
    active: bool = True,
) -> dict:
    """Create an active manual document and its first version atomically."""
    actor_id = _require_admin(acting_user_id)
    if not isinstance(title, str) or not title.strip():
        raise ReferenceServiceError("Tên tài liệu không được để trống.")
    title = title.strip()
    if len(title) > 250:
        raise ReferenceServiceError("Tên tài liệu không được vượt quá 250 ký tự.")
    description = _validate_optional_text(description, "Mô tả", 2000)
    version_note = _validate_optional_text(version_note, "Ghi chú phiên bản", 1000)
    source_filename = _validate_optional_text(source_filename, "Tên tệp", 255)
    if source_type not in ("manual", "upload"):
        raise ReferenceServiceError("Loại nguồn tài liệu không hợp lệ.")
    original, normalized = _validate_content(content)
    embedding_blob = _embedding_blobs([normalized], embedder)[0]
    result = repository.add_reference_document(
        # CSV uses document titles as stable `dataset:<id>` keys. Keep manual
        # identifiers in their own namespace so future CSV syncs cannot attach
        # a manual record to a dataset document.
        title=f"manual:{title}",
        description=description,
        original_text=original,
        normalized_text=normalized,
        content_hash=_hash(normalized),
        note=version_note,
        created_by=actor_id,
        source_filename=source_filename,
        embedding_blob=embedding_blob,
        model_name=MODEL_NAME,
        model_revision=MODEL_REVISION,
        dimension=EMBEDDING_DIMENSION,
        source_type=source_type,
        active=bool(active),
    )
    return {
        **result,
        "tieu_de": title,
        "so_phien_ban": 1,
        "dang_hoat_dong": bool(active),
    }


def create_reference_version(
    document_id: int,
    content: str,
    acting_user_id: int,
    version_note: str | None = None,
    source_filename: str | None = None,
    embedder=None,
    source_type: str = "manual",
) -> dict:
    """Append a manual version, keeping old versions and CSV imports intact."""
    actor_id = _require_admin(acting_user_id)
    try:
        document_id = int(document_id)
    except (TypeError, ValueError) as error:
        raise ReferenceServiceError("Mã tài liệu không hợp lệ.") from error
    if document_id <= 0:
        raise ReferenceServiceError("Mã tài liệu không hợp lệ.")
    if repository.get_reference_document_detail(document_id) is None:
        raise repository.ReferenceDocumentNotFound(f"Không tìm thấy tài liệu #{document_id}.")
    version_note = _validate_optional_text(version_note, "Ghi chú phiên bản", 1000)
    source_filename = _validate_optional_text(source_filename, "Tên tệp", 255)
    if source_type not in ("manual", "upload"):
        raise ReferenceServiceError("Loại nguồn phiên bản không hợp lệ.")
    original, normalized = _validate_content(content)
    embedding_blob = _embedding_blobs([normalized], embedder)[0]
    return repository.create_reference_version(
        document_id=document_id,
        original_text=original,
        normalized_text=normalized,
        content_hash=_hash(normalized),
        note=version_note,
        created_by=actor_id,
        source_filename=source_filename,
        embedding_blob=embedding_blob,
        model_name=MODEL_NAME,
        model_revision=MODEL_REVISION,
        dimension=EMBEDDING_DIMENSION,
        source_type=source_type,
    )


def activate_reference_document(document_id: int, acting_user_id: int, embedder=None) -> bool:
    _require_admin(acting_user_id)
    try:
        document_id = int(document_id)
    except (TypeError, ValueError) as error:
        raise ReferenceServiceError("Mã tài liệu không hợp lệ.") from error
    state = repository.get_latest_version_embedding_state(
        document_id, MODEL_NAME, MODEL_REVISION, EMBEDDING_DIMENSION
    )
    if state is None:
        raise repository.ReferenceDocumentNotFound(f"Không tìm thấy tài liệu #{document_id}.")
    if state["ma_phien_ban_tai_lieu"] is None:
        raise repository.ReferenceDocumentStateError("Tài liệu chưa có phiên bản để kích hoạt.")
    missing = [segment for segment in state["segments"] if not segment["has_vector"]]
    vectors: dict[int, bytes] = {}
    if missing:
        contents = []
        for segment in missing:
            normalized = normalize_text(segment["noi_dung_chuan_hoa"] or "")
            if not normalized:
                raise repository.ReferenceDocumentStateError("Phiên bản có đoạn rỗng, không thể kích hoạt.")
            contents.append(normalized)
        blobs = _embedding_blobs(contents, embedder)
        vectors = {int(segment["ma_doan"]): blob for segment, blob in zip(missing, blobs)}
    return repository.activate_reference_document(
        document_id=document_id,
        expected_version_id=state["ma_phien_ban_tai_lieu"],
        missing_vectors=vectors,
        model_name=MODEL_NAME,
        model_revision=MODEL_REVISION,
        dimension=EMBEDDING_DIMENSION,
    )


def deactivate_reference_document(document_id: int, acting_user_id: int) -> bool:
    _require_admin(acting_user_id)
    try:
        document_id = int(document_id)
    except (TypeError, ValueError) as error:
        raise ReferenceServiceError("Mã tài liệu không hợp lệ.") from error
    return repository.deactivate_reference_document(document_id)


def list_reference_documents(
    acting_user_id: int,
    status: str = "all",
    search: str = "",
    limit: int = 100,
    offset: int = 0,
    source_filter: str = "all",
) -> list[dict]:
    _require_admin(acting_user_id)
    if status not in ("all", "active", "inactive"):
        raise ReferenceServiceError("Bộ lọc trạng thái phải là all, active hoặc inactive.")
    if not isinstance(search, str):
        raise ReferenceServiceError("Từ khóa tìm kiếm phải là văn bản.")
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 500:
        raise ReferenceServiceError("Giới hạn trang phải nằm trong khoảng 1–500.")
    if not isinstance(offset, int) or isinstance(offset, bool) or offset < 0:
        raise ReferenceServiceError("Vị trí trang không hợp lệ.")
    if source_filter not in ("all", "csv", "manual", "upload"):
        raise ReferenceServiceError("Bộ lọc nguồn không hợp lệ.")
    documents = repository.list_reference_documents(
        status, search, source_filter, limit, offset
    )
    for document in documents:
        if document["tieu_de"].startswith("manual:"):
            document["tieu_de"] = document["tieu_de"][len("manual:"):]
    return documents


def get_reference_document_detail(document_id: int, acting_user_id: int) -> dict | None:
    _require_admin(acting_user_id)
    try:
        document_id = int(document_id)
    except (TypeError, ValueError) as error:
        raise ReferenceServiceError("Mã tài liệu không hợp lệ.") from error
    if document_id <= 0:
        raise ReferenceServiceError("Mã tài liệu không hợp lệ.")
    detail = repository.get_reference_document_detail(document_id)
    if detail and detail["tieu_de"].startswith("manual:"):
        detail["tieu_de"] = detail["tieu_de"][len("manual:"):]
    return detail


def get_warehouse_overview_stats(acting_user_id: int) -> dict:
    _require_admin(acting_user_id)
    return repository.get_warehouse_overview_stats(
        MODEL_NAME, MODEL_REVISION, EMBEDDING_DIMENSION
    )


def create_reference_document(
    tieu_de: str,
    raw_text: str,
    acting_user_id: int,
    mo_ta: str = "",
    loai_nguon: str = "manual",
    ten_tap_tin_nguon: str | None = None,
    ghi_chu_thay_doi: str = "Khởi tạo tài liệu tham chiếu",
    dang_hoat_dong: int = 1,
    embedder=None,
) -> int:
    result = add_reference_document(
        tieu_de, raw_text, acting_user_id,
        description=mo_ta,
        version_note=ghi_chu_thay_doi,
        source_filename=ten_tap_tin_nguon,
        embedder=embedder,
        source_type=loai_nguon,
        active=bool(dang_hoat_dong),
    )
    return int(result["ma_tai_lieu"])


def create_document_version(
    ma_tai_lieu: int,
    raw_text: str,
    acting_user_id: int,
    loai_nguon: str = "manual",
    ten_tap_tin_nguon: str | None = None,
    ghi_chu_thay_doi: str = "",
    embedder=None,
) -> int:
    result = create_reference_version(
        ma_tai_lieu, raw_text, acting_user_id,
        version_note=ghi_chu_thay_doi,
        source_filename=ten_tap_tin_nguon,
        embedder=embedder,
        source_type=loai_nguon,
    )
    return int(result["so_phien_ban"])


def set_document_active_status(
    ma_tai_lieu: int,
    dang_hoat_dong: int,
    acting_user_id: int,
    embedder=None,
) -> bool:
    if int(dang_hoat_dong) == 1:
        return activate_reference_document(ma_tai_lieu, acting_user_id, embedder)
    return deactivate_reference_document(ma_tai_lieu, acting_user_id)


__all__ = [
    "ReferenceServiceError", "ReferencePermissionError", "can_manage_reference_corpus",
    "add_reference_document", "create_reference_version",
    "activate_reference_document", "deactivate_reference_document",
    "list_reference_documents", "get_reference_document_detail",
    "get_warehouse_overview_stats", "create_reference_document",
    "create_document_version", "set_document_active_status",
]
