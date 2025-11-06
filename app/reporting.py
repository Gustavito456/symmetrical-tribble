"""Excel export utilities for visitor data with agency analytics.

This module extends the reporting functionality to include an additional
"Agências" sheet and pie chart based on the tourism agency associated
with each visit.  The daily, monthly and yearly reports now list the
agency column alongside the existing columns, and each report contains
three pie charts for states, vehicles and agencies (when data exists).
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pandas as pd

from app import repository

EXPORT_DIR = Path("exports")


class NoDataError(RuntimeError):
    """Raised when there is no data available for the requested export."""


EXPORT_DIR.mkdir(parents=True, exist_ok=True)


def export_daily_report(date_value: dt.date) -> Path:
    df = repository.fetch_daily(date_value)
    if df.empty:
        raise NoDataError("Não há registros para o dia informado.")
    filename = EXPORT_DIR / f"relatorio_{date_value.strftime('%Y_%m_%d')}.xlsx"
    _build_workbook(
        filename,
        df,
        title=f"Relatório diário - {date_value.strftime('%d/%m/%Y')}",
        period_description="Visitantes do dia",
    )
    return filename


def export_monthly_report(year: int, month: int) -> Path:
    df = repository.fetch_month(year, month)
    if df.empty:
        raise NoDataError("Não há registros para o mês informado.")
    filename = EXPORT_DIR / f"relatorio_{year}_{month:02d}.xlsx"
    month_name = dt.date(year, month, 1).strftime("%B/%Y")
    _build_workbook(
        filename,
        df,
        title=f"Relatório mensal - {month_name}",
        period_description="Visitantes do mês",
    )
    return filename


def export_yearly_report(year: int) -> Path:
    df = repository.fetch_year(year)
    if df.empty:
        raise NoDataError("Não há registros para o ano informado.")
    filename = EXPORT_DIR / f"relatorio_{year}.xlsx"
    _build_workbook(
        filename,
        df,
        title=f"Relatório anual - {year}",
        period_description="Visitantes do ano",
    )
    return filename


def _build_workbook(path: Path, df: pd.DataFrame, *, title: str, period_description: str) -> None:
    # Aggregate totals for pie charts
    state_df = repository.aggregate_states(df)
    vehicle_df = repository.aggregate_vehicles(df)
    agency_df = repository.aggregate_agencies(df)
    country_df = repository.aggregate_countries(df)

    # Prepare display data for the "Dados" sheet
    display_df = df.copy()
    display_df["Data"] = display_df["visit_date"].dt.strftime("%d/%m/%Y")
    display_df.rename(
        columns={
            "visitor_count": "Qtd Visitantes",
            "city": "Cidade",
            "state": "Estado",
            "vehicle": "Veículo",
            "agency": "Agência",
            "country": "País",
        },
        inplace=True,
    )
    # Ensure the agency and country columns exist even if all values are NaN
    if "Agência" not in display_df.columns:
        display_df["Agência"] = ""
    if "País" not in display_df.columns:
        # Use uppercase default if missing
        display_df["País"] = ""
    display_df = display_df[
        ["Data", "Qtd Visitantes", "Cidade", "Estado", "País", "Veículo", "Agência"]
    ]

    # Prepare summary tables for pie chart sheets
    state_display = state_df.rename(columns={"state": "Estado", "visitors": "Visitantes"})
    vehicle_display = vehicle_df.rename(columns={"vehicle": "Veículo", "visitors": "Visitantes"})
    agency_display = agency_df.rename(columns={"agency": "Agência", "visitors": "Visitantes"})
    country_display = country_df.rename(columns={"country": "País", "visitors": "Visitantes"})

    with pd.ExcelWriter(path, engine="xlsxwriter") as writer:
        workbook = writer.book
        # Create the "Dados" sheet via xlsxwriter directly
        worksheet = workbook.add_worksheet("Dados")
        title_format = workbook.add_format({"bold": True, "font_size": 14})
        header_format = workbook.add_format({"bold": True, "bg_color": "#1F4E78", "font_color": "#FFFFFF"})

        worksheet.write("A1", title, title_format)
        worksheet.write("A2", period_description)
        # Use pandas to_excel to write data starting at row 4
        display_df.to_excel(writer, sheet_name="Dados", startrow=4, index=False)
        worksheet.set_row(4, None, header_format)
        # Set column widths; adjust for the additional "País" and "Agência" columns
        for col_idx, width in enumerate([12, 18, 22, 12, 16, 16, 20]):
            worksheet.set_column(col_idx, col_idx, width)

        # Helper to write summary sheet and chart
        def write_summary_sheet(name: str, table_df: pd.DataFrame, header: str) -> None:
            """Write a summary table and insert a pie chart for the provided dataframe."""
            # Write the dataframe to a new sheet
            table_df.to_excel(writer, sheet_name=name, index=False, startrow=1)
            sheet = writer.sheets[name]
            sheet.write("A1", header, header_format)
            # Add pie chart if there is data
            _add_pie_chart(workbook, sheet, len(table_df), name, f"{name}!$A$2:$B$%d")

        # Use sheet names without accented characters to avoid potential issues
        # with formulas in Excel referencing sheet names.
        if not state_df.empty:
            write_summary_sheet("Estados", state_display, "Total por estado")

        if not vehicle_df.empty:
            write_summary_sheet("Veiculos", vehicle_display, "Total por veículo")

        if not country_df.empty:
            write_summary_sheet("Paises", country_display, "Total por país")

        if not agency_df.empty:
            write_summary_sheet("Agencias", agency_display, "Total por agência")


def _add_pie_chart(workbook, sheet, data_length: int, title: str, range_template: str) -> None:
    """Add a pie chart to the given sheet using the specified data range."""
    if data_length == 0:
        return
    chart = workbook.add_chart({"type": "pie"})
    # data_length + 1 accounts for the header row written at row 1
    cell_range = range_template % (data_length + 1)
    chart.add_series({
        "name": title,
        "categories": cell_range.replace("$B$", "$A$"),
        "values": cell_range,
        "data_labels": {"percentage": True},
    })
    chart.set_title({"name": title})
    # Position the chart below the table starting at column D
    sheet.insert_chart("D2", chart, {"x_offset": 25, "y_offset": 10})
