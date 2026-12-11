"""Shared corpus initialization for the API."""

from threading import Lock

from plagiarism_checker.services.dataset_loader import load_dataset


def build_resources(dataset) -> dict:
    """Khởi tạo dataset, TF-IDF, Sentence-BERT và đồng bộ kho vector PostgreSQL."""
    import numpy as np
    from plagiarism_checker.services.check_service import build_reference_catalog
    from plagiarism_checker.matching.lexical_matching import TfidfLexicalMatcher
    from plagiarism_checker.services.semantic_indexing import build_reference_index, sync_reference_corpus
    from plagiarism_checker.matching.semantic_matching import SentenceBertMatcher
    from plagiarism_checker.repositories.semantic_storage import get_reference_catalog

    sync_reference_corpus(dataset)
    build_reference_index()

    stored_catalog = get_reference_catalog()
    reference_catalog = build_reference_catalog(dataset, stored_catalog)

    if not reference_catalog:
        return {
            "lexical_matcher": None,
            "semantic_matcher": None,
            "reference_catalog": [],
        }

    reference_texts = [item["reference_text"] for item in reference_catalog]
    lexical_matcher = TfidfLexicalMatcher().fit(reference_texts)

    semantic_matcher = SentenceBertMatcher().fit_from_embeddings(
        list(range(len(reference_catalog))),
        np.stack([item["embedding"] for item in reference_catalog]),
    )

    return {
        "lexical_matcher": lexical_matcher,
        "semantic_matcher": semantic_matcher,
        "reference_catalog": reference_catalog,
    }


def get_history_metadata() -> dict:
    """Recover CSV display labels without initializing the matching models."""
    try:
        rows = load_dataset()
    except (OSError, UnicodeError):
        return {}
    return {
        f"dataset:{row['pair_id']}": {"pair_id": row["pair_id"], "category": row.get("category", "N/A")}
        for row in rows if row.get("pair_id")
    }


_lock = Lock()
_cached = None


def get_resources():
    global _cached
    with _lock:
        if _cached is None:
            _cached = build_resources(load_dataset())
        return _cached


def invalidate_resources():
    global _cached
    with _lock:
        _cached = None
