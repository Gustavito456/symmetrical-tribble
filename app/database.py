"""SQLite database utilities for the visitor monitoring application."""
from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from typing import Iterable

DB_PATH = Path(os.getenv("VISITOR_DB_PATH", Path("data") / "visits.db"))


def ensure_database_directory() -> None:
    """Make sure the directory that holds the SQLite database exists."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)


def get_connection() -> sqlite3.Connection:
    """Return a SQLite connection configured with row access by column name."""
    ensure_database_directory()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def initialize_database() -> None:
    """Create the visits table if it does not already exist."""
    ensure_database_directory()
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS visits (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                visit_date TEXT NOT NULL,
                visitor_count INTEGER NOT NULL,
                city TEXT NOT NULL,
                state TEXT NOT NULL,
                vehicle TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """
        )


def seed_sample_data(rows: Iterable[tuple[str, int, str, str, str]] | None = None) -> None:
    """Insert sample rows into the database (primarily for manual testing)."""
    if not rows:
        return

    with get_connection() as conn:
        conn.executemany(
            """
            INSERT INTO visits (visit_date, visitor_count, city, state, vehicle)
            VALUES (?, ?, ?, ?, ?)
            """,
            list(rows),
        )
