import os
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from dotenv import load_dotenv
from psycopg import sql

from plagiarism_checker.core.config import POSTGRES_DSN_ENV, POSTGRES_SCHEMA_PATH

BACKEND_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_DIR / ".env", interpolate=False)


@pytest.fixture
def backend_database(monkeypatch):
    dsn = os.getenv("PLAGIARISM_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("PLAGIARISM_TEST_POSTGRES_DSN is unset")
    name = "similarity_test_" + uuid4().hex
    with psycopg.connect(dsn, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        try:
            target = psycopg.conninfo.make_conninfo(dsn, dbname=name)
            with psycopg.connect(target) as connection:
                connection.execute(POSTGRES_SCHEMA_PATH.read_text(encoding="utf-8"))
            monkeypatch.setenv(POSTGRES_DSN_ENV, target)
            yield
        finally:
            admin.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(name)))
