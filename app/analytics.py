"""Data aggregation helpers for dashboard visualisations."""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import Dict, List

import pandas as pd

from . import repository

MONTH_LABELS = [
    "Jan",
    "Fev",
    "Mar",
    "Abr",
    "Mai",
    "Jun",
    "Jul",
    "Ago",
    "Set",
    "Out",
    "Nov",
    "Dez",
]

MONTH_FULL_NAMES = {
    1: "Janeiro",
    2: "Fevereiro",
    3: "Março",
    4: "Abril",
    5: "Maio",
    6: "Junho",
    7: "Julho",
    8: "Agosto",
    9: "Setembro",
    10: "Outubro",
    11: "Novembro",
    12: "Dezembro",
}


@dataclass
class YearComparisonResult:
    months: List[str]
    series: Dict[int, List[int]]
    state_totals: pd.DataFrame
    vehicle_totals: pd.DataFrame


@dataclass
class MonthComparisonResult:
    weeks: List[str]
    series: Dict[str, List[int]]
    state_totals: pd.DataFrame
    vehicle_totals: pd.DataFrame


def compare_years(start_year: int, end_year: int) -> YearComparisonResult:
    if end_year < start_year:
        start_year, end_year = end_year, start_year
    start_date = dt.date(start_year, 1, 1)
    end_date = dt.date(end_year, 12, 31)
    df = repository.fetch_between(start_date, end_date)
    months = MONTH_LABELS

    series: Dict[int, List[int]] = {}
    for year in range(start_year, end_year + 1):
        year_df = df[df["visit_date"].dt.year == year]
        monthly = year_df.groupby(year_df["visit_date"].dt.month)["visitor_count"].sum()
        series[year] = [int(monthly.get(month, 0)) for month in range(1, 13)]

    state_totals = repository.aggregate_states(df)
    vehicle_totals = repository.aggregate_vehicles(df)
    return YearComparisonResult(months, series, state_totals, vehicle_totals)


def compare_months(
    reference_month: int,
    reference_year: int,
    comparison_month: int,
    comparison_year: int,
) -> MonthComparisonResult:
    ref_label = f"{MONTH_FULL_NAMES.get(reference_month, reference_month)} {reference_year}"
    cmp_label = f"{MONTH_FULL_NAMES.get(comparison_month, comparison_month)} {comparison_year}"

    ref_start = dt.date(reference_year, reference_month, 1)
    ref_end = _month_end(ref_start)
    cmp_start = dt.date(comparison_year, comparison_month, 1)
    cmp_end = _month_end(cmp_start)

    ref_df = repository.fetch_between(ref_start, ref_end)
    cmp_df = repository.fetch_between(cmp_start, cmp_end)

    weeks = _week_labels()
    series = {
        ref_label: _weekly_totals_for_month(ref_df, reference_year, reference_month),
        cmp_label: _weekly_totals_for_month(cmp_df, comparison_year, comparison_month),
    }
    state_totals = repository.aggregate_states(pd.concat([ref_df, cmp_df], ignore_index=True))
    vehicle_totals = repository.aggregate_vehicles(pd.concat([ref_df, cmp_df], ignore_index=True))
    return MonthComparisonResult(weeks, series, state_totals, vehicle_totals)


def _week_labels() -> List[str]:
    return ["Semana 1", "Semana 2", "Semana 3", "Semana 4", "Semana 5"]


def _week_of_month(date: dt.date) -> int:
    first_day = date.replace(day=1)
    adjusted_dom = date.day + first_day.weekday()
    return int((adjusted_dom - 1) / 7) + 1


def _weekly_totals_for_month(df: pd.DataFrame, year: int, month: int) -> List[int]:
    counts = [0, 0, 0, 0, 0]
    if df.empty:
        return counts
    subset = df[df["visit_date"].dt.month == month]
    for _, row in subset.iterrows():
        week = _week_of_month(row["visit_date"].date())
        counts[week - 1] += int(row["visitor_count"])
    return counts


def _month_end(date_value: dt.date) -> dt.date:
    next_month = date_value.replace(day=28) + dt.timedelta(days=4)
    return next_month - dt.timedelta(days=next_month.day)
