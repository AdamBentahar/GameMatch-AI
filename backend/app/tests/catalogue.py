"""Marks tests that need the imported Steam catalogue, which is too large for the repository."""

import sqlite3

import pytest
from app.config.settings import settings


def _platform_rows() -> int:
    url = settings.DATABASE_URL
    if "sqlite" not in url:
        return 0
    try:
        with sqlite3.connect(url.split("///", 1)[-1]) as conn:
            return conn.execute("select count(*) from game_platforms").fetchone()[0]
    except sqlite3.Error:
        return 0


requires_full_catalogue = pytest.mark.skipif(
    _platform_rows() < 100_000,
    reason="needs the full catalogue: run scripts/import_full_catalogue.py",
)
