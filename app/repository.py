"""Database-facing operations for visitor records with agency support.

This module wraps low-level database operations for creating, retrieving
and aggregating visit records.  It has been extended to record an
optional ``agency`` field per visit and to allow deletion of records by
their primary key.
"""

from __future__ import annotations

import datetime as dt
from typing import Iterable, List, Sequence

import pandas as pd

from app.database import get_connection

DATE_FMT = "%Y-%m-%d"


def add_visit(
    visit_date: dt.date,
    visitor_count: int,
    city: str,
    state: str,
    vehicle: str,
    agency: str | None = None,
    country: str | None = None,
) -> None:
    """
    Insert a new visit record into the database.

    Parameters
    ----------
    visit_date : datetime.date
        The date of the visit.
    visitor_count : int
        Number of visitors recorded.
    city : str
        Name of the city.
    state : str
        Two-letter state abbreviation.
    vehicle : str
        Mode of transport (e.g., "Carro", "Ônibus").
    agency : str | None, optional
        Name of the tourism agency or ``None`` if not applicable.
    """
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO visits (
                visit_date,
                visitor_count,
                city,
                state,
                vehicle,
                agency,
                country
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                visit_date.strftime(DATE_FMT),
                visitor_count,
                city.upper(),
                state.upper(),
                vehicle.upper(),
                agency.upper() if agency else None,
                country.upper() if country else None,
            ),
        )


def delete_visit(visit_id: int) -> None:
    """Remove a visit by its ID."""
    with get_connection() as conn:
        conn.execute("DELETE FROM visits WHERE id = ?", (visit_id,))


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
    """
    Fetch visits within an optional date range.

    Returns a list of dictionaries containing ``id``, ``visit_date``,
    ``visitor_count``, ``city``, ``state``, ``vehicle`` and ``agency`` keys.
    """
    where_clause, params = _build_date_filters(start, end)
    with get_connection() as conn:
        rows = conn.execute(
            f"""SELECT
                id,
                visit_date,
                visitor_count,
                city,
                state,
                vehicle,
                agency,
                country
            FROM visits {where_clause} ORDER BY visit_date DESC, id DESC""",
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
    return _fetch_to_dataframe(
        "strftime('%Y', visit_date) = ? AND strftime('%m', visit_date) = ?",
        [str(year), f"{month:02d}"],
    )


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


def aggregate_agencies(df: pd.DataFrame) -> pd.DataFrame:
    """
    Aggregate visitor counts by tourism agency.

    Parameters
    ----------
    df : pandas.DataFrame
        A dataframe returned from one of the fetch functions containing at
        least the columns ``agency`` and ``visitor_count``.

    Returns
    -------
    pandas.DataFrame
        A two-column dataframe with ``agency`` and ``visitors`` columns,
        sorted in descending order by visitor count.  Empty dataframes
        yield an empty result with matching column names.
    """
    if df.empty:
        return pd.DataFrame(columns=["agency", "visitors"])
    # Replace missing or empty agency values with a placeholder so that
    # visits without an agency are counted under a single label.
    df_copy = df.copy()
    df_copy["agency_clean"] = df_copy["agency"].fillna("Sem Agência").replace("", "Sem Agência")
    grouped = df_copy.groupby("agency_clean")["visitor_count"].sum().sort_values(ascending=False)
    result = grouped.rename("visitors").reset_index().rename(columns={"agency_clean": "agency"})
    return result

# New aggregation for countries
def aggregate_countries(df: pd.DataFrame) -> pd.DataFrame:
    """
    Aggregate visitor counts by country.

    Parameters
    ----------
    df : pandas.DataFrame
        A dataframe returned from one of the fetch functions containing at
        least the columns ``country`` and ``visitor_count``.

    Returns
    -------
    pandas.DataFrame
        A two-column dataframe with ``country`` and ``visitors`` columns,
        sorted in descending order by visitor count.  Empty dataframes
        yield an empty result with matching column names.
    """
    if df.empty:
        return pd.DataFrame(columns=["country", "visitors"])
    # Replace missing or empty country values with a placeholder so that
    # visits without a country are counted under a single label.
    df_copy = df.copy()
    df_copy["country_clean"] = df_copy["country"].fillna("Sem País").replace("", "Sem País")
    grouped = df_copy.groupby("country_clean")["visitor_count"].sum().sort_values(ascending=False)
    result = (
        grouped.rename("visitors").reset_index().rename(columns={"country_clean": "country"})
    )
    return result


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
        "SELECT visit_date as visit_date, visitor_count, city, state, vehicle, agency, country "
        "FROM visits "
        f"WHERE {where_clause} "
        "ORDER BY visit_date ASC, id ASC"
    )
    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    if not rows:
        return pd.DataFrame(
            columns=[
                "visit_date",
                "visitor_count",
                "city",
                "state",
                "vehicle",
                "agency",
                "country",
            ]
        )
    df = pd.DataFrame(
        rows,
        columns=[
            "visit_date",
            "visitor_count",
            "city",
            "state",
            "vehicle",
            "agency",
            "country",
        ],
    )
    df["visit_date"] = pd.to_datetime(df["visit_date"], format=DATE_FMT)
    return df
