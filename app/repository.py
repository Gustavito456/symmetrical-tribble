"""Database-facing operations for visitor records."""
from __future__ import annotations

import datetime as dt
from typing import Iterable, List, Sequence

import pandas as pd

from .database import get_connection

DATE_FMT = "%Y-%m-%d"


def add_visit(visit_date: dt.date, visitor_count: int, city: str, state: str, vehicle: str) -> None:
    """Insert a new visit record into the database."""
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO visits (visit_date, visitor_count, city, state, vehicle)
            VALUES (?, ?, ?, ?, ?)
            """,
            (visit_date.strftime(DATE_FMT), visitor_count, city.upper(), state.upper(), vehicle.upper()),
        )


def _build_date_filters(start: dt.date | None, end: dt.date | None) -> tuple[str, list[str]]:
    clauses: List[str] = []
    params: List[str] = []
    if start:
        clauses.append("visit_date >= ?")
        params.append(start.strftime(DATE_FMT))
    if end:
        clauses.append("visit_date <= ?")
        params.append(end.strftime(DATE_FMT))
    where_clause = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return where_clause, params


def fetch_visits(start: dt.date | None = None, end: dt.date | None = None) -> list[dict]:
    """Fetch visits within an optional date range."""
    where_clause, params = _build_date_filters(start, end)
    with get_connection() as conn:
        rows = conn.execute(
            f"SELECT id, visit_date, visitor_count, city, state, vehicle FROM visits {where_clause} ORDER BY visit_date DESC, id DESC",
            params,
        ).fetchall()
    return [dict(row) for row in rows]


def fetch_all_years() -> Sequence[int]:
    with get_connection() as conn:
        rows = conn.execute("SELECT DISTINCT strftime('%Y', visit_date) as year FROM visits ORDER BY year").fetchall()
    return [int(row["year"]) for row in rows if row["year"]]


def fetch_daily(date_value: dt.date) -> pd.DataFrame:
    return _fetch_to_dataframe("visit_date = ?", [date_value.strftime(DATE_FMT)])


def fetch_month(year: int, month: int) -> pd.DataFrame:
    return _fetch_to_dataframe("strftime('%Y', visit_date) = ? AND strftime('%m', visit_date) = ?", [str(year), f"{month:02d}"])


def fetch_year(year: int) -> pd.DataFrame:
    return _fetch_to_dataframe("strftime('%Y', visit_date) = ?", [str(year)])


def fetch_between(start: dt.date, end: dt.date) -> pd.DataFrame:
    return _fetch_to_dataframe("visit_date BETWEEN ? AND ?", [start.strftime(DATE_FMT), end.strftime(DATE_FMT)])


def aggregate_states(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["state", "visitors"])
    grouped = df.groupby("state")["visitor_count"].sum().sort_values(ascending=False)
    return grouped.rename("visitors").reset_index()


def aggregate_vehicles(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["vehicle", "visitors"])
    grouped = df.groupby("vehicle")["visitor_count"].sum().sort_values(ascending=False)
    return grouped.rename("visitors").reset_index()


def monthly_totals_by_year(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["year", "month", "visitor_count"])
    df = df.copy()
    df["year"] = df["visit_date"].dt.year
    df["month"] = df["visit_date"].dt.month
    grouped = df.groupby(["year", "month"])["visitor_count"].sum().reset_index()
    return grouped


def weekly_totals(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["year", "month", "week", "visitor_count"])
    df = df.copy()
    df["year"] = df["visit_date"].dt.year
    df["month"] = df["visit_date"].dt.month
    df["week"] = df["visit_date"].dt.to_period("W").apply(lambda p: p.week)
    grouped = df.groupby(["year", "month", "week"])["visitor_count"].sum().reset_index()
    return grouped.sort_values(["year", "month", "week"])  # ensure chronological order


def _fetch_to_dataframe(where_clause: str, params: Iterable[str]) -> pd.DataFrame:
    query = (
        "SELECT visit_date as visit_date, visitor_count, city, state, vehicle "
        "FROM visits "
        f"WHERE {where_clause} "
        "ORDER BY visit_date ASC, id ASC"
    )
    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    if not rows:
        return pd.DataFrame(columns=["visit_date", "visitor_count", "city", "state", "vehicle"])
    df = pd.DataFrame(rows, columns=["visit_date", "visitor_count", "city", "state", "vehicle"])
    df["visit_date"] = pd.to_datetime(df["visit_date"], format=DATE_FMT)
    return df
