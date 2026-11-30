import numpy as np
from pathlib import Path
from uuid import uuid4

from plagiarism_checker import database
from plagiarism_checker.semantic_indexing import (
    get_reference_segments,
    sync_reference_corpus,
)
from plagiarism_checker.semantic_storage import (
    get_reference_embeddings,
    save_reference_embedding,
)


def test_reference_embedding_sqlite_round_trip(monkeypatch):
    db_path = (
        Path(__file__).resolve().parents[1]
        / "storage"
        / f".test-semantic-storage-{uuid4().hex}.db"
    )
    monkeypatch.setattr(database, "DATABASE_PATH", db_path)

    try:
        source_records = [
            {
                "pair_id": "T001",
                "reference_text": "Trí tuệ nhân tạo hỗ trợ phân tích dữ liệu.",
            },
            {
                "pair_id": "T002",
                "reference_text": "Học máy là một nhánh của trí tuệ nhân tạo.",
            },
        ]
        result = sync_reference_corpus(source_records)
        assert result == {
            "documents_created": 2,
            "versions_created": 2,
            "segments_created": 2,
        }

        segments = get_reference_segments()
        assert len(segments) == 2

        expected_vectors = []
        for index, (segment_id, _) in enumerate(segments):
            vector = np.zeros(384, dtype=np.float32)
            vector[index] = 1.0
            expected_vectors.append(vector)
            save_reference_embedding(segment_id, vector)

        loaded = get_reference_embeddings()
        assert [row["reference_key"] for row in loaded] == [
            "dataset:T001",
            "dataset:T002",
        ]
        for actual, expected in zip(loaded, expected_vectors):
            np.testing.assert_array_equal(actual["embedding"], expected)

        # Re-syncing unchanged data must not create duplicate versions/segments.
        assert sync_reference_corpus(source_records) == {
            "documents_created": 0,
            "versions_created": 0,
            "segments_created": 0,
        }
    finally:
        if db_path.exists():
            db_path.unlink()
