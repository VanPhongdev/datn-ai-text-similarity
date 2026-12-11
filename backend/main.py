"""Local Uvicorn entry point for the backend."""

import sys
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent
load_dotenv(BACKEND_DIR / ".env", interpolate=False)
sys.path.insert(0, str(BACKEND_DIR / "src"))

from plagiarism_checker.api.main import app  # noqa: E402, F401
