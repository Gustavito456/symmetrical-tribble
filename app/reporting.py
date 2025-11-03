"""Excel export utilities for visitor data."""
from __future__ import annotations

import datetime as dt
from pathlib import Path

import pandas as pd

from . import repository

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
    state_df = repository.aggregate_states(df)
    vehicle_df = repository.aggregate_vehicles(df)
    state_display = state_df.rename(columns={"state": "Estado", "visitors": "Visitantes"})
    vehicle_display = vehicle_df.rename(columns={"vehicle": "Veículo", "visitors": "Visitantes"})

    display_df = df.copy()
    display_df["Data"] = display_df["visit_date"].dt.strftime("%d/%m/%Y")
    display_df.rename(
        columns={
            "visitor_count": "Qtd Visitantes",
            "city": "Cidade",
            "state": "Estado",
            "vehicle": "Veículo",
        },
        inplace=True,
    )
    display_df = display_df[["Data", "Qtd Visitantes", "Cidade", "Estado", "Veículo"]]

    with pd.ExcelWriter(path, engine="xlsxwriter") as writer:
        workbook = writer.book
        worksheet = workbook.add_worksheet("Dados")
        title_format = workbook.add_format({"bold": True, "font_size": 14})
        header_format = workbook.add_format({"bold": True, "bg_color": "#1F4E78", "font_color": "#FFFFFF"})

        worksheet.write("A1", title, title_format)
        worksheet.write("A2", period_description)
        display_df.to_excel(writer, sheet_name="Dados", startrow=4, index=False)
        worksheet.set_row(4, None, header_format)
        for col_idx, width in enumerate([12, 18, 22, 12, 16]):
            worksheet.set_column(col_idx, col_idx, width)

        if not state_df.empty:
            state_sheet = workbook.add_worksheet("Estados")
            state_display.to_excel(writer, sheet_name="Estados", index=False, startrow=1)
            state_sheet.write("A1", "Total por estado", header_format)
            _add_pie_chart(workbook, state_sheet, len(state_df), "Estados", "Estados!$A$2:$B$%d")

        if not vehicle_df.empty:
            vehicle_sheet = workbook.add_worksheet("Veículos")
            vehicle_display.to_excel(writer, sheet_name="Veículos", index=False, startrow=1)
            vehicle_sheet.write("A1", "Total por veículo", header_format)
            _add_pie_chart(workbook, vehicle_sheet, len(vehicle_df), "Veículos", "Veículos!$A$2:$B$%d")


def _add_pie_chart(workbook, sheet, data_length: int, title: str, range_template: str) -> None:
    chart = workbook.add_chart({"type": "pie"})
    cell_range = range_template % (data_length + 1)
    chart.add_series({
        "name": title,
        "categories": cell_range.replace("$B$", "$A$"),
        "values": cell_range,
        "data_labels": {"percentage": True},
    })
    chart.set_title({"name": title})
    sheet.insert_chart("D2", chart, {"x_offset": 25, "y_offset": 10})
