"""Tkinter based visitor monitoring application with agency and deletion support.

This version of the visitor app adds two key features over the original:

* A new input field on the ``Cadastro`` tab allowing the operator to specify
  the name of a tourism agency.  This value is stored in the database as
  the ``agency`` column.
* The ability to delete records directly from the ``Listagem`` tab.  A
  selected row may be removed via an ``Excluir`` button.  Deletion is
  confirmed with the user before proceeding.

The rest of the functionality (exporting reports and generating comparisons)
remains unchanged.
"""

from __future__ import annotations

import datetime as dt
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

import matplotlib

matplotlib.use("TkAgg")

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from app import analytics, reporting, repository
from app.database import initialize_database


class VisitorApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Controle de Visitantes")
        self.root.geometry("1200x750")

        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        self._build_entry_tab()
        self._build_listing_tab()
        self._build_export_tab()
        self._build_comparison_tab()

        self.refresh_listing()
        self._populate_year_inputs()

    # --- Cadastro -----------------------------------------------------
    def _build_entry_tab(self) -> None:
        self.entry_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.entry_tab, text="Cadastro")

        container = ttk.Frame(self.entry_tab, padding=20)
        container.pack(anchor=tk.N, fill=tk.X)

        self.date_var = tk.StringVar(value=dt.date.today().strftime("%Y-%m-%d"))
        self.count_var = tk.StringVar()
        self.city_var = tk.StringVar()
        self.state_var = tk.StringVar()
        # Set default country to BRASIL; user can edit if necessary
        self.country_var = tk.StringVar(value="BRASIL")
        self.vehicle_var = tk.StringVar()
        self.agency_var = tk.StringVar()

        self._add_labeled_entry(container, "Data (AAAA-MM-DD):", self.date_var, 0)
        self._add_labeled_entry(container, "Quantidade de visitantes:", self.count_var, 1)
        self._add_labeled_entry(container, "Cidade:", self.city_var, 2)
        self._add_labeled_entry(container, "Estado:", self.state_var, 3)
        self._add_labeled_entry(container, "País:", self.country_var, 4)
        self._add_labeled_entry(container, "Veículo:", self.vehicle_var, 5)
        self._add_labeled_entry(container, "Agência de turismo:", self.agency_var, 6)

        submit_btn = ttk.Button(container, text="Registrar", command=self._submit_entry)
        submit_btn.grid(row=7, column=0, columnspan=2, pady=15, sticky=tk.EW)

        for i in range(7):
            container.rowconfigure(i, pad=8)
        container.columnconfigure(1, weight=1)

    def _add_labeled_entry(self, parent: ttk.Frame, label: str, variable: tk.StringVar, row: int) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky=tk.W)
        entry = ttk.Entry(parent, textvariable=variable)
        entry.grid(row=row, column=1, sticky=tk.EW)

    def _submit_entry(self) -> None:
        try:
            visit_date = dt.datetime.strptime(self.date_var.get(), "%Y-%m-%d").date()
        except ValueError:
            messagebox.showerror("Data inválida", "Informe a data no formato AAAA-MM-DD.")
            return

        try:
            count = int(self.count_var.get())
            if count <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Quantidade inválida", "Informe um número inteiro positivo de visitantes.")
            return

        city = self.city_var.get().strip()
        state = self.state_var.get().strip()
        country = self.country_var.get().strip()
        vehicle = self.vehicle_var.get().strip()
        agency = self.agency_var.get().strip()

        if not city or not state or not vehicle:
            messagebox.showerror(
                "Campos obrigatórios", "Preencha cidade, estado e veículo."
            )
            return

        # Default to BRASIL if no country provided
        country_value = country if country else "BRASIL"
        repository.add_visit(
            visit_date,
            count,
            city,
            state,
            vehicle,
            agency if agency else None,
            country_value,
        )
        messagebox.showinfo("Registro salvo", "Visita cadastrada com sucesso!")
        self.count_var.set("")
        self.city_var.set("")
        self.state_var.set("")
        self.country_var.set("BRASIL")
        self.vehicle_var.set("")
        self.agency_var.set("")
        self.refresh_listing()
        self._populate_year_inputs()

    # --- Listagem -----------------------------------------------------
    def _build_listing_tab(self) -> None:
        self.list_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.list_tab, text="Listagem")

        filter_frame = ttk.Frame(self.list_tab, padding=10)
        filter_frame.pack(fill=tk.X)

        ttk.Label(filter_frame, text="De (AAAA-MM-DD):").grid(row=0, column=0, padx=5)
        ttk.Label(filter_frame, text="Até (AAAA-MM-DD):").grid(row=0, column=2, padx=5)
        self.filter_start_var = tk.StringVar()
        self.filter_end_var = tk.StringVar()
        ttk.Entry(filter_frame, textvariable=self.filter_start_var, width=15).grid(row=0, column=1)
        ttk.Entry(filter_frame, textvariable=self.filter_end_var, width=15).grid(row=0, column=3)
        ttk.Button(filter_frame, text="Filtrar", command=self.refresh_listing).grid(row=0, column=4, padx=10)
        ttk.Button(filter_frame, text="Limpar", command=self._clear_filters).grid(row=0, column=5, padx=10)
        ttk.Button(filter_frame, text="Excluir", command=self._delete_selected_visit).grid(row=0, column=6, padx=10)

        # Include the country and agency columns in the listing.
        columns = (
            "data",
            "quantidade",
            "cidade",
            "estado",
            "pais",
            "veiculo",
            "agencia",
        )
        self.list_tree = ttk.Treeview(
            self.list_tab, columns=columns, show="headings", height=20
        )
        headings = {
            "data": "Data",
            "quantidade": "Qtd",
            "cidade": "Cidade",
            "estado": "Estado",
            "pais": "País",
            "veiculo": "Veículo",
            "agencia": "Agência",
        }
        for col, title in headings.items():
            self.list_tree.heading(col, text=title)
            if col in ("cidade", "pais"):
                anchor = tk.W
            else:
                anchor = tk.CENTER
            # Provide slightly smaller width for País column
            if col == "pais":
                width = 100
            else:
                width = 140
            self.list_tree.column(col, anchor=anchor, width=width)
        self.list_tree.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

    def refresh_listing(self) -> None:
        # Clear existing rows
        for row in self.list_tree.get_children():
            self.list_tree.delete(row)

        start = self._parse_optional_date(self.filter_start_var.get())
        end = self._parse_optional_date(self.filter_end_var.get())

        visits = repository.fetch_visits(start, end)
        for visit in visits:
            self.list_tree.insert(
                "",
                tk.END,
                iid=str(visit["id"]),
                values=(
                    visit["visit_date"],
                    visit["visitor_count"],
                    visit["city"],
                    visit["state"],
                    visit.get("country", "") or "",
                    visit["vehicle"],
                    visit.get("agency", "") or "",
                ),
            )

    def _clear_filters(self) -> None:
        self.filter_start_var.set("")
        self.filter_end_var.set("")
        self.refresh_listing()

    def _parse_optional_date(self, value: str) -> dt.date | None:
        value = value.strip()
        if not value:
            return None
        try:
            return dt.datetime.strptime(value, "%Y-%m-%d").date()
        except ValueError:
            messagebox.showerror("Data inválida", "Use o formato AAAA-MM-DD nas buscas.")
            return None

    def _delete_selected_visit(self) -> None:
        selected = self.list_tree.selection()
        if not selected:
            messagebox.showwarning("Nenhuma seleção", "Selecione um registro para excluir.")
            return
        item_id = selected[0]
        # Confirm deletion
        if not messagebox.askyesno("Confirmar exclusão", "Deseja realmente excluir o registro selecionado?"):
            return
        try:
            repository.delete_visit(int(item_id))
        except Exception as exc:
            messagebox.showerror("Erro ao excluir", str(exc))
            return
        messagebox.showinfo("Excluído", "Registro removido com sucesso.")
        self.refresh_listing()
        self._populate_year_inputs()

    # --- Exportação ---------------------------------------------------
    def _build_export_tab(self) -> None:
        self.export_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.export_tab, text="Relatórios")

        container = ttk.Frame(self.export_tab, padding=20)
        container.pack(fill=tk.BOTH, expand=True)

        self._build_daily_export(container)
        self._build_monthly_export(container)
        self._build_yearly_export(container)

    def _build_daily_export(self, parent: ttk.Frame) -> None:
        frame = self._make_section(parent, "Exportar relatório diário")
        self.daily_date_var = tk.StringVar(value=dt.date.today().strftime("%Y-%m-%d"))
        self._add_labeled_entry(frame, "Data (AAAA-MM-DD):", self.daily_date_var, 0)
        ttk.Button(frame, text="Exportar", command=self._export_daily).grid(row=1, column=0, columnspan=2, pady=8, sticky=tk.EW)

    def _build_monthly_export(self, parent: ttk.Frame) -> None:
        frame = self._make_section(parent, "Exportar relatório mensal")
        self.month_year_var = tk.StringVar(value=str(dt.date.today().year))
        self.month_month_var = tk.StringVar(value=str(dt.date.today().month))
        self._add_labeled_entry(frame, "Ano (AAAA):", self.month_year_var, 0)
        self._add_labeled_entry(frame, "Mês (1-12):", self.month_month_var, 1)
        ttk.Button(frame, text="Exportar", command=self._export_monthly).grid(row=2, column=0, columnspan=2, pady=8, sticky=tk.EW)

    def _build_yearly_export(self, parent: ttk.Frame) -> None:
        frame = self._make_section(parent, "Exportar relatório anual")
        self.year_year_var = tk.StringVar(value=str(dt.date.today().year))
        self._add_labeled_entry(frame, "Ano (AAAA):", self.year_year_var, 0)
        ttk.Button(frame, text="Exportar", command=self._export_yearly).grid(row=1, column=0, columnspan=2, pady=8, sticky=tk.EW)

    def _make_section(self, parent: ttk.Frame, title: str) -> ttk.Frame:
        frame = ttk.LabelFrame(parent, text=title, padding=15)
        frame.pack(fill=tk.X, pady=10)
        frame.columnconfigure(1, weight=1)
        return frame

    def _export_daily(self) -> None:
        try:
            date_value = dt.datetime.strptime(self.daily_date_var.get(), "%Y-%m-%d").date()
        except ValueError:
            messagebox.showerror("Data inválida", "Informe a data no formato AAAA-MM-DD.")
            return
        self._run_export(lambda: reporting.export_daily_report(date_value))

    def _export_monthly(self) -> None:
        try:
            year = int(self.month_year_var.get())
            month = int(self.month_month_var.get())
            dt.date(year, month, 1)
        except ValueError:
            messagebox.showerror("Período inválido", "Informe ano e mês válidos.")
            return
        self._run_export(lambda: reporting.export_monthly_report(year, month))

    def _export_yearly(self) -> None:
        try:
            year = int(self.year_year_var.get())
        except ValueError:
            messagebox.showerror("Ano inválido", "Informe um ano válido.")
            return
        self._run_export(lambda: reporting.export_yearly_report(year))

    def _run_export(self, export_callable) -> None:
        try:
            path = export_callable()
        except reporting.NoDataError as exc:
            messagebox.showwarning("Sem dados", str(exc))
            return
        messagebox.showinfo("Exportação concluída", f"Arquivo gerado em: {Path(path).resolve()}")

    # --- Comparações --------------------------------------------------
    def _build_comparison_tab(self) -> None:
        self.comparison_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.comparison_tab, text="Comparações")

        frame = ttk.Frame(self.comparison_tab, padding=10)
        frame.pack(fill=tk.BOTH, expand=True)

        self.compare_notebook = ttk.Notebook(frame)
        self.compare_notebook.pack(fill=tk.BOTH, expand=True)

        self._build_year_comparison_tab()
        self._build_month_comparison_tab()

    def _build_year_comparison_tab(self) -> None:
        tab = ttk.Frame(self.compare_notebook)
        self.compare_notebook.add(tab, text="Anos")

        controls = ttk.Frame(tab, padding=10)
        controls.pack(fill=tk.X)

        self.year_start_var = tk.StringVar()
        self.year_end_var = tk.StringVar()
        ttk.Label(controls, text="Ano inicial:").grid(row=0, column=0, padx=5)
        ttk.Entry(controls, textvariable=self.year_start_var, width=8).grid(row=0, column=1)
        ttk.Label(controls, text="Ano final:").grid(row=0, column=2, padx=5)
        ttk.Entry(controls, textvariable=self.year_end_var, width=8).grid(row=0, column=3)
        ttk.Button(controls, text="Gerar", command=self._generate_year_comparison).grid(row=0, column=4, padx=10)

        charts = ttk.Frame(tab)
        charts.pack(fill=tk.BOTH, expand=True)

        self.year_line_fig, self.year_line_canvas = self._make_figure(charts)
        self.year_line_fig.subplots_adjust(bottom=0.15)

        # Create two rows of pie charts: first for Estados and Veículos; second for Países and Agências.
        row1 = ttk.Frame(charts)
        row1.pack(fill=tk.BOTH, expand=True)
        self.year_state_fig, self.year_state_canvas = self._make_figure(
            row1, width=4, height=3
        )
        self.year_vehicle_fig, self.year_vehicle_canvas = self._make_figure(
            row1, width=4, height=3
        )

        row2 = ttk.Frame(charts)
        row2.pack(fill=tk.BOTH, expand=True)
        self.year_country_fig, self.year_country_canvas = self._make_figure(
            row2, width=4, height=3
        )
        self.year_agency_fig, self.year_agency_canvas = self._make_figure(
            row2, width=4, height=3
        )

    def _build_month_comparison_tab(self) -> None:
        tab = ttk.Frame(self.compare_notebook)
        self.compare_notebook.add(tab, text="Meses")

        controls = ttk.Frame(tab, padding=10)
        controls.pack(fill=tk.X)

        months = [str(i) for i in range(1, 13)]
        current_year = dt.date.today().year
        ttk.Label(controls, text="Mês referência:").grid(row=0, column=0, padx=5)
        self.ref_month_var = tk.StringVar(value=str(dt.date.today().month))
        ttk.Combobox(controls, textvariable=self.ref_month_var, values=months, width=5).grid(row=0, column=1)
        ttk.Label(controls, text="Ano referência:").grid(row=0, column=2, padx=5)
        self.ref_year_var = tk.StringVar(value=str(current_year))
        ttk.Entry(controls, textvariable=self.ref_year_var, width=8).grid(row=0, column=3)

        ttk.Label(controls, text="Mês comparação:").grid(row=0, column=4, padx=5)
        self.cmp_month_var = tk.StringVar(value=str(dt.date.today().month))
        ttk.Combobox(controls, textvariable=self.cmp_month_var, values=months, width=5).grid(row=0, column=5)
        ttk.Label(controls, text="Ano comparação:").grid(row=0, column=6, padx=5)
        self.cmp_year_var = tk.StringVar(value=str(current_year))
        ttk.Entry(controls, textvariable=self.cmp_year_var, width=8).grid(row=0, column=7)

        ttk.Button(controls, text="Gerar", command=self._generate_month_comparison).grid(row=0, column=8, padx=10)

        charts = ttk.Frame(tab)
        charts.pack(fill=tk.BOTH, expand=True)
        self.month_line_fig, self.month_line_canvas = self._make_figure(charts)
        self.month_line_fig.subplots_adjust(bottom=0.18)

        # Create two rows of pie charts: first for Estados and Veículos; second for Países and Agências.
        row1 = ttk.Frame(charts)
        row1.pack(fill=tk.BOTH, expand=True)
        self.month_state_fig, self.month_state_canvas = self._make_figure(
            row1, width=4, height=3
        )
        self.month_vehicle_fig, self.month_vehicle_canvas = self._make_figure(
            row1, width=4, height=3
        )

        row2 = ttk.Frame(charts)
        row2.pack(fill=tk.BOTH, expand=True)
        self.month_country_fig, self.month_country_canvas = self._make_figure(
            row2, width=4, height=3
        )
        self.month_agency_fig, self.month_agency_canvas = self._make_figure(
            row2, width=4, height=3
        )

    def _make_figure(self, parent: ttk.Frame, width: float = 6.0, height: float = 4.0):
        figure = Figure(figsize=(width, height), dpi=100)
        canvas = FigureCanvasTkAgg(figure, master=parent)
        canvas.get_tk_widget().pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10, pady=10)
        return figure, canvas

    def _generate_year_comparison(self) -> None:
        try:
            start_year = int(self.year_start_var.get())
            end_year = int(self.year_end_var.get())
        except ValueError:
            messagebox.showerror("Entrada inválida", "Informe anos válidos para a comparação.")
            return

        result = analytics.compare_years(start_year, end_year)
        ax = self.year_line_fig.gca()
        ax.clear()
        for year, values in result.series.items():
            ax.plot(result.months, values, marker="o", label=str(year))
        ax.set_title("Visitantes por mês")
        ax.set_xlabel("Mês")
        ax.set_ylabel("Quantidade")
        ax.legend()
        self.year_line_canvas.draw()

        self._populate_pie(
            self.year_state_fig, self.year_state_canvas, result.state_totals, "Estados"
        )
        self._populate_pie(
            self.year_vehicle_fig,
            self.year_vehicle_canvas,
            result.vehicle_totals,
            "Veículos",
        )
        self._populate_pie(
            self.year_country_fig,
            self.year_country_canvas,
            result.country_totals,
            "Países",
        )
        # Populate the agency pie chart using the new agency_totals attribute
        self._populate_pie(
            self.year_agency_fig,
            self.year_agency_canvas,
            result.agency_totals,
            "Agências",
        )

    def _generate_month_comparison(self) -> None:
        try:
            ref_month = int(self.ref_month_var.get())
            ref_year = int(self.ref_year_var.get())
            cmp_month = int(self.cmp_month_var.get())
            cmp_year = int(self.cmp_year_var.get())
            dt.date(ref_year, ref_month, 1)
            dt.date(cmp_year, cmp_month, 1)
        except ValueError:
            messagebox.showerror("Entrada inválida", "Informe meses e anos válidos.")
            return

        result = analytics.compare_months(ref_month, ref_year, cmp_month, cmp_year)
        ax = self.month_line_fig.gca()
        ax.clear()
        for label, values in result.series.items():
            ax.plot(result.weeks, values, marker="o", label=label)
        ax.set_title("Visitantes por semana")
        ax.set_xlabel("Semana")
        ax.set_ylabel("Quantidade")
        ax.legend()
        self.month_line_canvas.draw()

        self._populate_pie(
            self.month_state_fig, self.month_state_canvas, result.state_totals, "Estados"
        )
        self._populate_pie(
            self.month_vehicle_fig,
            self.month_vehicle_canvas,
            result.vehicle_totals,
            "Veículos",
        )
        self._populate_pie(
            self.month_country_fig,
            self.month_country_canvas,
            result.country_totals,
            "Países",
        )
        # Populate the agency pie chart using the aggregated totals computed
        # from the combined reference and comparison months.
        self._populate_pie(
            self.month_agency_fig,
            self.month_agency_canvas,
            result.agency_totals,
            "Agências",
        )

    def _populate_pie(self, figure: Figure, canvas: FigureCanvasTkAgg, df, title: str) -> None:
        figure.clf()
        ax = figure.add_subplot(111)
        if df.empty:
            ax.text(0.5, 0.5, "Sem dados", ha="center", va="center")
            ax.axis("off")
        else:
            ax.pie(df.iloc[:, 1], labels=df.iloc[:, 0], autopct="%1.1f%%")
            ax.set_title(title)
        canvas.draw()

    def _populate_year_inputs(self) -> None:
        years = repository.fetch_all_years()
        if years:
            self.year_start_var.set(str(years[0]))
            self.year_end_var.set(str(years[-1]))
        else:
            current_year = str(dt.date.today().year)
            self.year_start_var.set(current_year)
            self.year_end_var.set(current_year)


def main() -> None:
    initialize_database()
    root = tk.Tk()
    VisitorApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
