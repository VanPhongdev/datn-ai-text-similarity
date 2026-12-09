from pathlib import Path
from uuid import uuid4

import numpy as np
import pytest
from datetime import date

from plagiarism_checker import database
from plagiarism_checker.database import managed_connection
from plagiarism_checker.reference_service import (
    ReferencePermissionError,
    ReferenceServiceError,
    activate_reference_document,
    add_reference_document,
    can_manage_reference_corpus,
    create_reference_version,
    create_document_version,
    create_reference_document,
    deactivate_reference_document,
    get_reference_document_detail,
    get_warehouse_chart_data,
    get_warehouse_overview_stats,
    import_reference_batch,
    list_pending_embeddings,
    list_warehouse_versions,
    list_reference_documents,
    prepare_reference_import,
    set_document_active_status,
    sync_pending_embeddings,
)
from plagiarism_checker.check_service import build_reference_catalog
from plagiarism_checker.semantic_indexing import sync_reference_corpus
from plagiarism_checker.semantic_storage import get_reference_catalog, save_reference_embedding


class _FakeEmbedder:
    def encode(self, texts):
        result = np.zeros((len(texts), 384), dtype=np.float32)
        for index in range(len(texts)):
            result[index, index % 384] = 1.0
        return result


@pytest.fixture
def warehouse_db(monkeypatch):
    db_path = Path(__file__).resolve().parents[1] / "storage" / f".test-reference-{uuid4().hex}.db"
    monkeypatch.setattr(database, "DATABASE_PATH", db_path)
    database.initialize_schema()
    with managed_connection() as con:
        con.execute("INSERT INTO nguoi_dung (ten_dang_nhap, mat_khau_bam, ten_hien_thi, vai_tro, trang_thai) VALUES ('admin_ref', 'x', 'Admin', 'admin', 'active')")
        con.execute("INSERT INTO nguoi_dung (ten_dang_nhap, mat_khau_bam, ten_hien_thi, vai_tro, trang_thai) VALUES ('standard_ref', 'x', 'Standard User', 'user', 'active')")
        con.execute("INSERT INTO nguoi_dung (ten_dang_nhap, mat_khau_bam, ten_hien_thi, vai_tro, trang_thai) VALUES ('normal_ref', 'x', 'Normal', 'user', 'active')")
        con.execute("INSERT INTO nguoi_dung (ten_dang_nhap, mat_khau_bam, ten_hien_thi, vai_tro, trang_thai) VALUES ('disabled_ref', 'x', 'Disabled', 'user', 'disabled')")
    try:
        yield {"admin": 1, "standard_user": 2, "normal": 3, "disabled": 4}
    finally:
        if db_path.exists():
            db_path.unlink()


def test_add_manual_document_and_keep_csv_documents_separate(warehouse_db, monkeypatch):
    dataset = [{"pair_id": "P001", "reference_text": "CSV source content."}]
    sync_reference_corpus(dataset)
    from plagiarism_checker.semantic_indexing import get_reference_segments
    for segment_id, _ in get_reference_segments():
        save_reference_embedding(segment_id, np.eye(384, dtype=np.float32)[0])

    created = add_reference_document(
        "Manual Study", "New reference content for comparison.", warehouse_db["admin"],
        description="A manual source", version_note="Initial version", embedder=_FakeEmbedder(),
    )
    assert created["so_phien_ban"] == 1
    assert created["dang_hoat_dong"] is True
    catalog = get_reference_catalog()
    keys = {item["reference_key"] for item in catalog}
    assert "dataset:P001" in keys
    assert "manual:Manual Study" in keys
    all_references = build_reference_catalog(dataset, catalog)
    assert {item["reference_key"] for item in all_references} == {"dataset:P001", "manual:Manual Study"}
    docs = list_reference_documents(warehouse_db["admin"])
    assert any(item["tieu_de"] == "Manual Study" for item in docs)
    assert any(item["tieu_de"] == "dataset:P001" for item in docs)


def test_add_rejects_empty_duplicate_and_non_admin(warehouse_db, monkeypatch):
    with pytest.raises(ReferencePermissionError):
        add_reference_document("Blocked", "Text", warehouse_db["normal"], embedder=_FakeEmbedder())
    with pytest.raises(ReferenceServiceError, match="không được để trống"):
        add_reference_document("Empty", "  ", warehouse_db["admin"], embedder=_FakeEmbedder())
    add_reference_document("Unique", "Content", warehouse_db["admin"], embedder=_FakeEmbedder())
    with pytest.raises(Exception, match="cùng tiêu đề"):
        add_reference_document("unique", "Other content", warehouse_db["admin"], embedder=_FakeEmbedder())


def test_warehouse_charts_count_current_source_and_coverage(warehouse_db):
    admin = warehouse_db["admin"]
    with pytest.raises(ReferencePermissionError):
        get_warehouse_chart_data(warehouse_db["normal"])
    assert get_warehouse_chart_data(admin) == {"sources": [], "timeline": [], "required": 0, "ready": 0}

    created = add_reference_document("Chart source", "Initial content.", admin, embedder=_FakeEmbedder())
    create_reference_version(created["ma_tai_lieu"], "A newer version of this document.", admin,
                             source_type="upload", embedder=_FakeEmbedder())
    data = get_warehouse_chart_data(admin)
    assert data["sources"] == [("upload", 1)]
    assert sum(added for _, added, _ in data["timeline"]) == 1
    assert sum(updated for _, _, updated in data["timeline"]) == 1
    assert data["required"] == data["ready"] == 1

    deactivate_reference_document(created["ma_tai_lieu"], admin)
    data = get_warehouse_chart_data(admin)
    assert data["sources"] == [("upload", 1)]
    assert data["required"] == data["ready"] == 0


def test_batch_import_skips_invalid_and_duplicate_files(warehouse_db):
    admin = warehouse_db["admin"]
    files = [
        ("valid.txt", "Văn bản mới".encode()),
        ("duplicate.txt", "Văn bản   mới".encode()),
        ("invalid.docx", b"invalid office document"),
        ("second.txt", b"Second source"),
    ]
    rows = prepare_reference_import(files, admin)
    assert [r["status"] for r in rows] == ["Sẵn sàng", "Trùng nội dung", "Không hợp lệ", "Sẵn sàng"]
    with pytest.raises(ReferencePermissionError):
        import_reference_batch(rows, warehouse_db["normal"], embedder=_FakeEmbedder())
    results = import_reference_batch(rows, admin, embedder=_FakeEmbedder())
    assert [r["status"] for r in results] == ["Đã nhập", "Trùng nội dung", "Không hợp lệ", "Đã nhập"]
    retry = import_reference_batch(rows, admin, embedder=_FakeEmbedder())
    assert [r["status"] for r in retry] == ["Trùng nội dung", "Trùng nội dung", "Không hợp lệ", "Trùng nội dung"]
    assert len(list_reference_documents(admin)) == 2
    assert len(list_warehouse_versions(admin, source="upload", creator="admin_ref")) == 2
    assert not list_warehouse_versions(admin, source="csv")
    assert not list_warehouse_versions(admin, end_date=date(2000, 1, 1))


def test_manual_sync_retries_only_failed_current_segments(warehouse_db):
    admin = warehouse_db["admin"]
    sync_reference_corpus([
        {"pair_id": "SYNC1", "reference_text": "First source"},
        {"pair_id": "SYNC2", "reference_text": "Second source"},
    ])
    pending = list_pending_embeddings(admin)
    ids = {row["ma_doan"] for row in pending}
    failed_id = pending[1]["ma_doan"]

    class PartialEmbedder(_FakeEmbedder):
        def encode(self, texts):
            if texts == ["Second source"]:
                raise RuntimeError("Temporary model error")
            return super().encode(texts)

    with pytest.raises(ReferencePermissionError):
        sync_pending_embeddings(warehouse_db["normal"], ids, embedder=_FakeEmbedder())
    results = sync_pending_embeddings(admin, ids, embedder=PartialEmbedder())
    assert [r["status"] for r in results] == ["Đã đồng bộ", "Lỗi đồng bộ"]
    assert [r["ma_doan"] for r in list_pending_embeddings(admin)] == [failed_id]
    retry = sync_pending_embeddings(admin, ids, embedder=_FakeEmbedder())
    assert [r["ma_doan"] for r in retry] == [failed_id]
    assert not list_pending_embeddings(admin)
    assert len(get_reference_catalog()) == 2
    with managed_connection() as con:
        con.execute("UPDATE vector_nhung SET so_chieu = 128 WHERE ma_doan = ?", (failed_id,))
    document = get_reference_document_detail(pending[1]["ma_tai_lieu"], admin)
    assert document["current_segments"][0]["has_vector"] is False
    assert sync_pending_embeddings(admin, ids, embedder=_FakeEmbedder())[0]["ma_doan"] == failed_id
    assert not list_pending_embeddings(admin)


def test_versions_are_append_only_latest_is_used_and_details_are_returned(warehouse_db, monkeypatch):
    first = add_reference_document(
        "Versioned", "First version of the reference.", warehouse_db["admin"],
        version_note="Original", embedder=_FakeEmbedder(),
    )
    second = create_reference_version(
        first["ma_tai_lieu"], "Second version has changed wording.", warehouse_db["admin"],
        version_note="Updated source", embedder=_FakeEmbedder(),
    )
    third = create_reference_version(
        first["ma_tai_lieu"], "Third version is the newest.", warehouse_db["admin"],
        embedder=_FakeEmbedder(),
    )
    assert [second["so_phien_ban"], third["so_phien_ban"]] == [2, 3]
    detail = get_reference_document_detail(first["ma_tai_lieu"], warehouse_db["admin"])
    assert [version["so_phien_ban"] for version in detail["versions"]] == [3, 2, 1]
    assert detail["versions"][2]["van_ban_goc"] == "First version of the reference."
    assert detail["versions"][1]["ghi_chu_thay_doi"] == "Updated source"
    catalog = get_reference_catalog()
    latest = next(item for item in catalog if item["reference_key"] == "manual:Versioned")
    assert latest["ma_phien_ban_tai_lieu"] == third["ma_phien_ban_tai_lieu"]
    assert latest["noi_dung_goc"] == "Third version is the newest."
    matcher_catalog = build_reference_catalog([], catalog)
    assert len(matcher_catalog) == 1
    assert matcher_catalog[0]["ma_phien_ban_tai_lieu"] == third["ma_phien_ban_tai_lieu"]
    with pytest.raises(Exception, match="Không tìm thấy"):
        create_reference_version(9999, "Some text", warehouse_db["admin"], embedder=_FakeEmbedder())
    with pytest.raises(ReferenceServiceError, match="không được để trống"):
        create_reference_version(first["ma_tai_lieu"], " ", warehouse_db["admin"], embedder=_FakeEmbedder())


def test_activation_deactivation_and_catalog_filters(warehouse_db, monkeypatch):
    created = add_reference_document("Toggle", "Toggle source text.", warehouse_db["admin"], embedder=_FakeEmbedder())
    doc_id = created["ma_tai_lieu"]
    assert deactivate_reference_document(doc_id, warehouse_db["admin"]) is True
    assert deactivate_reference_document(doc_id, warehouse_db["admin"]) is False
    assert not any(item["ma_tai_lieu"] == doc_id for item in get_reference_catalog())
    assert list_reference_documents(warehouse_db["admin"], status="inactive", search="Toggle")[0]["ma_tai_lieu"] == doc_id
    assert activate_reference_document(doc_id, warehouse_db["admin"], embedder=_FakeEmbedder()) is True
    assert activate_reference_document(doc_id, warehouse_db["admin"], embedder=_FakeEmbedder()) is False
    assert any(item["ma_tai_lieu"] == doc_id for item in get_reference_catalog())
    assert get_reference_document_detail(123456, warehouse_db["admin"]) is None


def test_permission_uses_database_role_and_status(warehouse_db):
    assert can_manage_reference_corpus(warehouse_db["admin"]) is True
    assert can_manage_reference_corpus(warehouse_db["standard_user"]) is False
    assert can_manage_reference_corpus(warehouse_db["normal"]) is False
    assert can_manage_reference_corpus(warehouse_db["disabled"]) is False
    assert can_manage_reference_corpus(9999) is False
    with pytest.raises(ReferencePermissionError):
        create_reference_version(1, "text", warehouse_db["normal"], embedder=_FakeEmbedder())
    with pytest.raises(ReferencePermissionError):
        activate_reference_document(1, warehouse_db["normal"], embedder=_FakeEmbedder())
    with pytest.raises(ReferencePermissionError):
        deactivate_reference_document(1, warehouse_db["normal"])


def test_warehouse_page_operations_use_the_authorized_service(warehouse_db):
    admin_id = warehouse_db["admin"]
    embedder = _FakeEmbedder()
    document_id = create_reference_document(
        tieu_de="Warehouse API document",
        raw_text="Reference text for the warehouse service.",
        acting_user_id=admin_id,
        mo_ta="Service API test",
        ghi_chu_thay_doi="Initial version",
        embedder=embedder,
    )
    stats = get_warehouse_overview_stats(admin_id)
    assert stats["total_docs"] == 1
    assert stats["active_docs"] == 1
    assert stats["total_versions"] == 1

    docs = list_reference_documents(admin_id, search="Warehouse API", source_filter="manual")
    assert docs[0]["ma_tai_lieu"] == document_id
    assert docs[0]["so_phien_ban_hien_co"] == 1
    detail = get_reference_document_detail(document_id, admin_id)
    assert detail["current_segments"][0]["has_vector"] is True

    version_number = create_document_version(
        ma_tai_lieu=document_id,
        raw_text="Updated reference text for the warehouse service.",
        acting_user_id=admin_id,
        ghi_chu_thay_doi="Updated version",
        embedder=embedder,
    )
    assert version_number == 2
    assert set_document_active_status(document_id, 0, admin_id) is True
    inactive_docs = list_reference_documents(admin_id, status="inactive")
    assert inactive_docs[0]["ma_tai_lieu"] == document_id

    with pytest.raises(ReferencePermissionError):
        get_warehouse_overview_stats(warehouse_db["normal"])


def test_document_without_version_cannot_be_activated(warehouse_db, monkeypatch):
    with managed_connection() as con:
        document_id = con.execute(
            "INSERT INTO tai_lieu_tham_chieu (tieu_de, dang_hoat_dong) VALUES ('manual:No Version', 0)"
        ).lastrowid
    with pytest.raises(Exception, match="chưa có phiên bản"):
        activate_reference_document(document_id, warehouse_db["admin"], embedder=_FakeEmbedder())




def test_manual_versions_do_not_duplicate_or_overwrite_csv_sync(warehouse_db, monkeypatch):
    original_dataset = [{"pair_id": "PCSV", "reference_text": "Original CSV version."}]
    sync_reference_corpus(original_dataset)
    with managed_connection() as con:
        document_id = con.execute(
            "SELECT ma_tai_lieu FROM tai_lieu_tham_chieu WHERE tieu_de = 'dataset:PCSV'"
        ).fetchone()[0]
    manual = create_reference_version(
        document_id,
        "Manually curated content.",
        warehouse_db["admin"],
        version_note="Manual curation",
        embedder=_FakeEmbedder(),
    )
    assert manual["so_phien_ban"] == 2
    assert sync_reference_corpus(original_dataset)["versions_created"] == 0
    with managed_connection() as con:
        assert con.execute(
            "SELECT MAX(so_phien_ban) FROM phien_ban_tai_lieu WHERE ma_tai_lieu = ?",
            (document_id,),
        ).fetchone()[0] == 2
    changed_dataset = [{"pair_id": "PCSV", "reference_text": "Updated CSV source."}]
    assert sync_reference_corpus(changed_dataset)["versions_created"] == 1
    detail = get_reference_document_detail(document_id, warehouse_db["admin"])
    assert detail["versions"][0]["loai_nguon"] == "csv"
    assert detail["versions"][1]["loai_nguon"] == "manual"
    assert detail["versions"][1]["van_ban_goc"] == "Manually curated content."

