"""Fast, read-only resource stub for the isolated Playwright server (UI_DEV only)."""

import os
import sys
from pathlib import Path


if os.environ.get("UI_DEV") == "1":
    project_root = Path(__file__).resolve().parents[1]
    source_root = project_root / "src"
    if str(source_root) not in sys.path:
        sys.path.insert(0, str(source_root))
    try:
        from plagiarism_checker.dataset_loader import load_dataset
        import views.ui_shared as ui_shared

        dataset = load_dataset()
        catalog = [
            {"pair_id": str(row.get("pair_id", "")), "reference_key": f"dataset:{row.get('pair_id', '')}"}
            for row in dataset
        ]
        metadata = {
            f"dataset:{row.get('pair_id', '')}": {
                "pair_id": str(row.get("pair_id", "")),
                "category": str(row.get("category", "N/A")),
            }
            for row in dataset
        }

        def _ui_test_resources():
            return {
                "lexical_matcher": None,
                "semantic_matcher": None,
                "dataset": dataset,
                "reference_catalog": catalog,
                "metadata_by_key": metadata,
            }

        ui_shared.initialize_system_resources = _ui_test_resources
    except Exception as error:
        print(f"UI_DEV resource bootstrap failed: {error}", file=sys.stderr)

