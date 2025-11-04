"""SQLite database utilities for the visitor monitoring application.

This version of the module adds support for optional ``agency`` and
``country`` fields that record the name of a tourism agency and country
(if any) associated with each visit. It also ensures that legacy
databases are transparently upgraded to include the new columns.
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from typing import Iterable

# The location of the SQLite database file.  A custom path can be supplied
# via the ``VISITOR_DB_PATH`` environment variable.  Otherwise a file
# ``data/visits.db`` relative to the current working directory is used.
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
    """
    Create the visits table if it does not already exist and upgrade
    existing tables to include the ``agency`` column.

    The database schema looks like this::

        visits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            visit_date TEXT NOT NULL,
            visitor_count INTEGER NOT NULL,
            city TEXT NOT NULL,
            state TEXT NOT NULL,
            vehicle TEXT NOT NULL,
            agency TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )

    If a legacy database without the ``agency`` column is present, an
    ``ALTER TABLE`` command is issued to add the column.
    """
    ensure_database_directory()
    with get_connection() as conn:
        # Create the table if it doesn't exist.  Including ``agency`` in
        # the definition ensures new databases have the column from the
        # outset.
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS visits (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                visit_date TEXT NOT NULL,
                visitor_count INTEGER NOT NULL,
                city TEXT NOT NULL,
                state TEXT NOT NULL,
                vehicle TEXT NOT NULL,
                agency TEXT,
                country TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        # Attempt to add the ``agency`` and ``country`` columns to legacy
        # tables.  These operations will fail gracefully if the columns
        # already exist.
        for column in ("agency", "country"):
            try:
                conn.execute(f"ALTER TABLE visits ADD COLUMN {column} TEXT")
            except sqlite3.OperationalError:
                # The column already exists or the table schema does not allow
                # alteration.  In either case, ignore the error.
                pass


def seed_sample_data(rows: Iterable[tuple[str, int, str, str, str, str | None]] | None = None) -> None:
    """
    Insert sample rows into the database (primarily for manual testing).

    Each row should be a tuple of ``(date, count, city, state, vehicle, agency)``.
    """
    if not rows:
        return

    with get_connection() as conn:
        conn.executemany(
            """
            INSERT INTO visits (visit_date, visitor_count, city, state, vehicle, agency)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            list(rows),
        )