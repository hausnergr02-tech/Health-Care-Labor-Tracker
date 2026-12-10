"""Manager portal with a Home workspace and isolated single-section views."""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .calculations import CHOOSE_PLACEHOLDER, format_week_label
from .db import Database, User, export_rows_to_csv
from .theme import (
    COLORS,
    FONTS,
    create_home_feature_card,
    create_scrolled_treeview,
    insert_zebra_row,
)


class SessionNotesDialog(tk.Toplevel):
    """Modal popup displaying full session notes with a top-right X close button."""

    def __init__(self, parent: tk.Misc, entry: dict) -> None:
        super().__init__(parent)
        self.entry = entry
        self.title("Session Notes")
        self.resizable(False, False)
        self.configure(background=COLORS["surface"])
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        self._build_ui()

    def _build_ui(self) -> None:
        wrapper = ttk.Frame(self, style="Surface.TFrame", padding=20)
        wrapper.pack(fill="both", expand=True)

        header = ttk.Frame(wrapper, style="Surface.TFrame")
        header.pack(fill="x", pady=(0, 12))
        ttk.Label(
            header,
            text=f"Session Notes — {self.entry['client_acronym']}",
            style="SurfaceHeading.TLabel",
        ).pack(side="left")

        close_btn = tk.Button(
            header,
            text="X",
            command=self.destroy,
            bg="#E2E8F0",
            fg=COLORS["text"],
            activebackground="#CBD5E1",
            activeforeground=COLORS["text"],
            font=FONTS["body_bold"],
            relief="flat",
            width=3,
            cursor="hand2",
        )
        close_btn.pack(side="right")

        time_window = (
            f"{self.entry['time_in']} - {self.entry['time_out']}"
            if self.entry.get("time_in") and self.entry.get("time_out")
            else "-"
        )
        meta = (
            f"Employee: {self.entry['employee_name']}   |   "
            f"Date: {self.entry['work_date']}   |   "
            f"Time In/Out: {time_window} ({self.entry['care_hours']:.2f} hrs)"
        )
        ttk.Label(wrapper, text=meta, style="Muted.TLabel").pack(anchor="w", pady=(0, 10))

        notes_box = tk.Text(
            wrapper,
            height=7,
            width=54,
            font=FONTS["body"],
            relief="solid",
            borderwidth=1,
            wrap="word",
            bg=COLORS["surface_alt"],
            fg=COLORS["text"],
            padx=10,
            pady=8,
        )
        notes_box.insert("1.0", self.entry["notes"] or "No notes recorded for this session.")
        notes_box.configure(state="disabled")
        notes_box.pack(fill="both", expand=True)


class ManagerDashboard(ttk.Frame):
    """Manager portal supporting Home navigation and single-section views."""

    def __init__(self, parent: tk.Misc, db: Database, user: User) -> None:
        super().__init__(parent)
        self.db = db
        self.user = user

        self._confirmed_week_key: str | None = None
        self._current_report_type = "raw"
        self._current_export_headers: list[str] = []
        self._current_export_rows: list[list[object]] = []
        self._client_entries_by_row: dict[str, dict] = {}
        self._client_sections: dict[str, dict[str, object]] = {}

        self.home_frame = ttk.Frame(self)
        self.section_shell = ttk.Frame(self)
        self.section_title_var = tk.StringVar()

        self._build_home_view()
        self._build_section_shell()
        self.show_home()

    # ------------------------------------------------------------------
    # Pre-Section Home Workspace
    # ------------------------------------------------------------------
    def _build_home_view(self) -> None:
        wrapper = ttk.Frame(self.home_frame, padding=(32, 28))
        wrapper.pack(fill="both", expand=True)

        ttk.Label(wrapper, text="Manager Workspace", style="Hero.TLabel").pack(anchor="w")
        ttk.Label(
            wrapper,
            text="Choose a section below to inspect weekly timesheet logs, manage staff pay rates, or configure client acronyms.",
            style="BgMuted.TLabel",
        ).pack(anchor="w", pady=(4, 24))

        cards = ttk.Frame(wrapper)
        cards.pack(anchor="w")

        create_home_feature_card(
            cards,
            badge="Weekly Reports",
            title="Timesheet Logs",
            description="Choose a week to view consolidated entries, generate Labor or Client summaries, and export CSVs.",
            button_text="Open Timesheet Logs",
            command=lambda: self.open_section("logs"),
        ).grid(row=0, column=0, sticky="nsew", padx=(0, 16))

        create_home_feature_card(
            cards,
            badge="Payroll & Config",
            title="Staff & Pay Rates",
            description="Review staff certifications and update employee hourly pay rates.",
            button_text="Open Staff & Pay Rates",
            command=lambda: self.open_section("staff"),
        ).grid(row=0, column=1, sticky="nsew", padx=(0, 16))

        create_home_feature_card(
            cards,
            badge="Client Privacy",
            title="Client Acronyms",
            description="Register or deactivate short client acronyms so real patient names are never stored.",
            button_text="Open Client Acronyms",
            command=lambda: self.open_section("clients"),
        ).grid(row=0, column=2, sticky="nsew")

    def show_home(self) -> None:
        self.section_shell.pack_forget()
        self.home_frame.pack(fill="both", expand=True)

    def open_section(self, section_key: str) -> None:
        self.home_frame.pack_forget()
        self.section_shell.pack(fill="both", expand=True)

        self.logs_frame.pack_forget()
        self.staff_frame.pack_forget()
        self.clients_frame.pack_forget()

        if section_key == "logs":
            self.section_title_var.set("Timesheet Logs")
            self.refresh_weeks()
            self.logs_frame.pack(fill="both", expand=True)
        elif section_key == "staff":
            self.section_title_var.set("Staff & Pay Rates")
            self.refresh_staff()
            self.staff_frame.pack(fill="both", expand=True)
        else:
            self.section_title_var.set("Client Acronyms")
            self.refresh_clients()
            self.clients_frame.pack(fill="both", expand=True)

    # ------------------------------------------------------------------
    # Single-Section Shell (No Tabs Visible)
    # ------------------------------------------------------------------
    def _build_section_shell(self) -> None:
        nav_bar = ttk.Frame(self.section_shell, padding=(18, 12, 18, 8))
        nav_bar.pack(fill="x")
        ttk.Button(
            nav_bar,
            text="← Back to Home",
            style="Secondary.TButton",
            command=self.show_home,
        ).pack(side="left")
        ttk.Label(
            nav_bar,
            textvariable=self.section_title_var,
            style="Hero.TLabel",
        ).pack(side="left", padx=(16, 0))

        self.section_body = ttk.Frame(self.section_shell, padding=(18, 0, 18, 18))
        self.section_body.pack(fill="both", expand=True)

        self.logs_frame = ttk.Frame(self.section_body, style="Card.TFrame", padding=22)
        self.staff_frame = ttk.Frame(self.section_body, style="Card.TFrame", padding=22)
        self.clients_frame = ttk.Frame(self.section_body, style="Card.TFrame", padding=22)

        self._build_timesheet_logs_view(self.logs_frame)
        self._build_staff_view(self.staff_frame)
        self._build_clients_view(self.clients_frame)

    # ------------------------------------------------------------------
    # Section 1: Timesheet Logs (Confirm Week -> Consolidated -> Summaries)
    # ------------------------------------------------------------------
    def _build_timesheet_logs_view(self, container: ttk.Frame) -> None:
        controls = ttk.Frame(container, style="Surface.TFrame")
        controls.pack(fill="x", pady=(0, 12))

        ttk.Label(controls, text="Reference Week:", style="SurfaceHeading.TLabel").pack(
            side="left"
        )
        self.week_label_to_key: dict[str, str] = {}
        self.selected_week_var = tk.StringVar(value=CHOOSE_PLACEHOLDER)
        self.week_combo = ttk.Combobox(
            controls, textvariable=self.selected_week_var, state="readonly", width=44
        )
        self.week_combo.pack(side="left", padx=(10, 8))
        self.week_combo.bind("<<ComboboxSelected>>", lambda _e: self._on_week_selection_changed())

        ttk.Button(
            controls, text="Confirm Week", style="Primary.TButton", command=self._confirm_week
        ).pack(side="left", padx=(0, 8))

        ttk.Button(
            controls, text="Refresh", style="Secondary.TButton", command=self.refresh_weeks
        ).pack(side="left")

        # Action bar stays hidden until the manager confirms a week
        self.action_bar = ttk.Frame(container, style="Surface.TFrame")
        ttk.Button(
            self.action_bar,
            text="Consolidated Entries",
            style="Secondary.TButton",
            command=self._show_raw_entries,
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            self.action_bar,
            text="Create Weekly Labor Summary",
            style="Primary.TButton",
            command=self._show_labor_summary,
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            self.action_bar,
            text="Create Client Summary",
            style="Primary.TButton",
            command=self._show_client_summary,
        ).pack(side="left")

        self.report_title_var = tk.StringVar(
            value="Choose a reference week above and click Confirm Week."
        )
        ttk.Label(container, textvariable=self.report_title_var, style="SurfaceHeading.TLabel").pack(
            anchor="w", pady=(6, 4)
        )

        self.report_totals_var = tk.StringVar(value="")
        ttk.Label(container, textvariable=self.report_totals_var, style="Muted.TLabel").pack(
            anchor="w", pady=(0, 8)
        )

        # Pack bottom footer BEFORE report_container so the bottom-right CSV button stays pinned
        self.bottom_bar = ttk.Frame(container, style="Surface.TFrame")
        self.bottom_bar.pack(side="bottom", fill="x", pady=(12, 0))
        self.download_btn = ttk.Button(
            self.bottom_bar,
            text="Download Summary (CSV)",
            style="Primary.TButton",
            command=self._download_current_summary,
        )

        self.report_container = ttk.Frame(container, style="Surface.TFrame")
        self.report_container.pack(fill="both", expand=True)

    def refresh_weeks(self) -> None:
        """Reload weeks from DB and revert Timesheet Logs to its initial state."""
        weeks = self.db.get_all_weeks()
        self.week_label_to_key = {format_week_label(w): w for w in weeks}
        self.week_combo["values"] = [CHOOSE_PLACEHOLDER, *self.week_label_to_key.keys()]
        self.selected_week_var.set(CHOOSE_PLACEHOLDER)
        self._reset_to_unconfirmed()

    def _on_week_selection_changed(self) -> None:
        chosen_key = self.week_label_to_key.get(self.selected_week_var.get())
        if chosen_key != self._confirmed_week_key:
            self._reset_to_unconfirmed()

    def _reset_to_unconfirmed(self) -> None:
        self._confirmed_week_key = None
        self._current_report_type = "raw"
        self.action_bar.pack_forget()
        self.download_btn.pack_forget()
        self._clear_report_area("")
        self.report_title_var.set("Choose a reference week above and click Confirm Week.")

    def _confirm_week(self) -> None:
        chosen = self.selected_week_var.get()
        if chosen == CHOOSE_PLACEHOLDER or chosen not in self.week_label_to_key:
            messagebox.showwarning(
                "Choose a Week",
                "Please choose a week from the dropdown before confirming.",
                parent=self,
            )
            return

        self._confirmed_week_key = self.week_label_to_key[chosen]
        self.action_bar.pack(fill="x", pady=(0, 8), before=self.report_container)
        self._show_raw_entries()

    def _clear_report_area(self, message: str = "") -> None:
        for child in self.report_container.winfo_children():
            child.destroy()
        self._current_export_headers = []
        self._current_export_rows = []
        self._client_entries_by_row = {}
        self._client_sections = {}
        self.report_totals_var.set(message)

    def _show_raw_entries(self) -> None:
        self._current_report_type = "raw"
        self.download_btn.pack_forget()
        week_key = self._confirmed_week_key
        if not week_key:
            return

        rows = self.db.get_weekly_raw_entries(week_key)
        self._clear_report_area()
        self.report_title_var.set(f"Consolidated Weekly Entries — {format_week_label(week_key)}")
        self.report_totals_var.set(f"Total Logged Sessions: {len(rows)}")

        columns = [
            ("work_date", "Date", 100, "center"),
            ("employee_name", "Employee", 150, "w"),
            ("client_acronym", "Client Acronym", 115, "center"),
            ("time_window", "Time In/Out", 155, "center"),
            ("care_hours", "Total Hrs", 85, "e"),
            ("drive_miles", "Drive Miles", 90, "e"),
            ("notes", "Notes", 270, "w"),
        ]
        tree = create_scrolled_treeview(self.report_container, columns, height=11)

        headers = [col[1] for col in columns]
        export_rows: list[list[object]] = []
        for idx, r in enumerate(rows):
            window = (
                f"{r['time_in']} - {r['time_out']}"
                if r["time_in"] and r["time_out"]
                else "-"
            )
            vals = (
                r["work_date"],
                r["employee_name"],
                r["client_acronym"],
                window,
                f"{r['care_hours']:.2f}",
                f"{r['drive_miles']:.2f}",
                r["notes"],
            )
            insert_zebra_row(tree, vals, idx)
            export_rows.append(list(vals))

        self._current_export_headers = headers
        self._current_export_rows = export_rows

    def _show_labor_summary(self) -> None:
        self._current_report_type = "labor"
        week_key = self._confirmed_week_key
        if not week_key:
            return

        rows, totals = self.db.get_weekly_labor_summary(week_key)
        self._clear_report_area()
        self.report_title_var.set(f"Weekly Labor Summary — {format_week_label(week_key)}")
        self.report_totals_var.set(
            f"Employees: {len(rows)}  |  Time In/Out: {totals['care_hours']:.2f} hrs  |  "
            f"Miles: {totals['drive_miles']:.2f}  |  Total Gross Pay: ${totals['gross_pay']:.2f}"
        )

        columns = [
            ("employee_name", "Employee", 155, "w"),
            ("sessions", "Sessions", 75, "center"),
            ("care_hours", "Time In/Out (hrs)", 120, "e"),
            ("drive_miles", "Drive Miles", 90, "e"),
            ("care_pay_rate", "Hourly Rate", 95, "e"),
            ("mileage_rate", "Mile Rate", 85, "e"),
            ("care_pay", "Hourly Pay", 95, "e"),
            ("mileage_reimbursement", "Mileage Reimb.", 110, "e"),
            ("gross_pay", "Gross Pay", 100, "e"),
        ]
        tree = create_scrolled_treeview(self.report_container, columns, height=11)

        headers = [col[1] for col in columns]
        export_rows: list[list[object]] = []
        for idx, r in enumerate(rows):
            vals = (
                r["employee_name"],
                r["sessions"],
                f"{r['care_hours']:.2f}",
                f"{r['drive_miles']:.2f}",
                f"${r['care_pay_rate']:.2f}",
                f"${r['mileage_rate']:.2f}",
                f"${r['care_pay']:.2f}",
                f"${r['mileage_reimbursement']:.2f}",
                f"${r['gross_pay']:.2f}",
            )
            insert_zebra_row(tree, vals, idx)
            export_rows.append(list(vals))

        if rows:
            total_vals = (
                "TOTAL",
                totals["sessions"],
                f"{totals['care_hours']:.2f}",
                f"{totals['drive_miles']:.2f}",
                "-",
                "-",
                f"${totals['care_pay']:.2f}",
                f"${totals['mileage_reimbursement']:.2f}",
                f"${totals['gross_pay']:.2f}",
            )
            insert_zebra_row(tree, total_vals, len(rows), is_total=True)
            export_rows.append(list(total_vals))

        self._current_export_headers = headers
        self._current_export_rows = export_rows
        self.download_btn.pack(side="right")

    def _show_client_summary(self) -> None:
        self._current_report_type = "client"
        week_key = self._confirmed_week_key
        if not week_key:
            return

        self._clear_report_area()
        self.report_title_var.set(f"Client Summary — {format_week_label(week_key)}")
        summary_rows, _ = self.db.get_weekly_client_summary(week_key)
        self.report_totals_var.set("")

        table = ttk.Frame(self.report_container, style="Surface.TFrame")
        table.pack(fill="both", expand=True)

        header = ttk.Frame(table, style="Surface.TFrame")
        header.pack(fill="x")
        for column, (label, weight, anchor) in enumerate(
            (("Client", 5, "w"), ("Total Hours", 2, "e"), ("", 1, "center"))
        ):
            header.grid_columnconfigure(column, weight=weight)
            ttk.Label(
                header, text=label, style="SurfaceHeading.TLabel", anchor=anchor,
                padding=(8, 7),
            ).grid(row=0, column=column, sticky="ew")

        canvas_area = ttk.Frame(table, style="Surface.TFrame")
        canvas_area.pack(fill="both", expand=True)
        canvas = tk.Canvas(
            canvas_area, background=COLORS["surface"], highlightthickness=0,
        )
        scrollbar = ttk.Scrollbar(canvas_area, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        rows_frame = ttk.Frame(canvas, style="Surface.TFrame")
        canvas_window = canvas.create_window((0, 0), window=rows_frame, anchor="nw")
        rows_frame.bind(
            "<Configure>",
            lambda _event: canvas.configure(scrollregion=canvas.bbox("all")),
        )
        canvas.bind(
            "<Configure>",
            lambda event: canvas.itemconfigure(canvas_window, width=event.width),
        )
        self.client_summary_canvas = canvas

        export_headers = ["Client Acronym", "Employee", "Date", "Time In/Out", "Session Time (hrs)", "Notes"]
        export_rows: list[list[object]] = []
        for index, client in enumerate(summary_rows):
            section_key = f"client-{index}"
            entries = self.db.get_weekly_client_entries(week_key, client["client_acronym"])
            parent_row = ttk.Frame(
                rows_frame, style="Surface.TFrame" if index % 2 else "Card.TFrame",
                padding=(8, 4),
            )
            parent_row.pack(fill="x")
            for column, weight in enumerate((5, 2, 1)):
                parent_row.grid_columnconfigure(column, weight=weight)
            ttk.Label(
                parent_row, text=client["client_acronym"], style="Surface.TLabel",
                anchor="w", padding=(0, 5),
            ).grid(row=0, column=0, sticky="ew")
            ttk.Label(
                parent_row, text=f"{client['care_hours']:.2f}", style="Surface.TLabel",
                anchor="e", padding=(0, 5),
            ).grid(row=0, column=1, sticky="ew")
            details = ttk.Frame(rows_frame, style="Surface.TFrame", padding=(12, 5, 12, 9))
            arrow = ttk.Button(parent_row, text="▼", width=3)
            arrow.grid(row=0, column=2, sticky="e")
            self._client_sections[section_key] = {
                "row": parent_row,
                "details": details,
                "arrow": arrow,
                "entries": entries,
                "expanded": False,
            }
            arrow.configure(command=lambda key=section_key: self._toggle_client_sessions(key))
            for entry in entries:
                window = (
                    f"{entry['time_in']} - {entry['time_out']}"
                    if entry["time_in"] and entry["time_out"] else "-"
                )
                export_rows.append([
                    entry["client_acronym"], entry["employee_name"], entry["work_date"],
                    window, f"{entry['care_hours']:.2f}", entry["notes"],
                ])

        self._current_export_headers = export_headers
        self._current_export_rows = export_rows

        self.download_btn.pack(side="right")

    def _toggle_client_sessions(self, section_key: str) -> None:
        section = self._client_sections[section_key]
        details = section["details"]
        arrow = section["arrow"]
        if section["expanded"]:
            details.pack_forget()
            arrow.configure(text="▼")
            section["expanded"] = False
            for row_id in list(self._client_entries_by_row):
                if row_id.startswith(f"{section_key}-session-"):
                    del self._client_entries_by_row[row_id]
            return

        for child in details.winfo_children():
            child.destroy()
        for column, weight in enumerate((4, 3, 2, 1)):
            details.grid_columnconfigure(column, weight=weight)
        for column, (label, anchor) in enumerate(
            (("Employee", "w"), ("Time In/Out", "center"),
             ("Session Time (hrs)", "e"), ("Notes", "center"))
        ):
            ttk.Label(
                details, text=label, style="Muted.TLabel", anchor=anchor,
                padding=(6, 5),
            ).grid(row=0, column=column, sticky="ew")

        for index, entry in enumerate(section["entries"]):
            row = ttk.Frame(details, style="Surface.TFrame")
            row.grid(row=index + 1, column=0, columnspan=4, sticky="ew")
            for column, weight in enumerate((4, 3, 2, 1)):
                row.grid_columnconfigure(column, weight=weight)
            window = (
                f"{entry['time_in']} - {entry['time_out']}"
                if entry["time_in"] and entry["time_out"] else "-"
            )
            for column, (value, anchor) in enumerate(
                ((entry["employee_name"], "w"), (window, "center"),
                 (f"{entry['care_hours']:.2f}", "e"))
            ):
                ttk.Label(
                    row, text=value, style="Surface.TLabel", anchor=anchor,
                    padding=(6, 5),
                ).grid(row=0, column=column, sticky="ew")
            row_id = f"{section_key}-session-{index}"
            self._client_entries_by_row[row_id] = entry
            ttk.Button(
                row, text="Notes", style="Secondary.TButton",
                command=lambda key=row_id: self.open_session_notes_popup(key),
            ).grid(row=0, column=3, sticky="e", padx=4, pady=2)

        details.pack(fill="x", after=section["row"])
        arrow.configure(text="▲")
        section["expanded"] = True

    def open_session_notes_popup(self, row_id: str) -> SessionNotesDialog | None:
        """Open the session notes popup for the specified client summary row."""
        entry = self._client_entries_by_row.get(row_id)
        if entry is None:
            return None
        return SessionNotesDialog(self, entry)

    def _download_current_summary(self) -> None:
        week_key = self._confirmed_week_key
        if not week_key or not self._current_export_rows:
            messagebox.showwarning(
                "Nothing to Download",
                "Please select a summary with data before downloading.",
                parent=self,
            )
            return

        default_name = f"{self._current_report_type}_summary_{week_key}.csv"
        filepath = filedialog.asksaveasfilename(
            parent=self,
            title="Save Weekly Summary CSV",
            initialfile=default_name,
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if not filepath:
            return

        saved_path = export_rows_to_csv(
            filepath, self._current_export_headers, self._current_export_rows
        )
        messagebox.showinfo(
            "Download Complete",
            f"Summary saved successfully to:\n{saved_path}",
            parent=self,
        )

    # ------------------------------------------------------------------
    # Section 2: Staff & Pay Rates
    # ------------------------------------------------------------------
    def _build_staff_view(self, container: ttk.Frame) -> None:
        top = ttk.Frame(container, style="Surface.TFrame")
        top.pack(fill="x", pady=(0, 8))
        ttk.Label(top, text="Staff & Pay Rates", style="SurfaceHeading.TLabel").pack(side="left")
        ttk.Button(
            top, text="Refresh", style="Secondary.TButton", command=self.refresh_staff
        ).pack(side="right")

        columns = [
            ("id", "ID", 50, "center"),
            ("full_name", "Full Name", 185, "w"),
            ("username", "Username", 130, "w"),
            ("role", "Role", 95, "center"),
            ("certification_title", "Certification Title", 170, "center"),
            ("care_pay_rate", "Hourly Rate ($/hr)", 130, "e"),
        ]
        self.staff_tree = create_scrolled_treeview(container, columns, height=9)
        self.staff_tree.bind("<<TreeviewSelect>>", lambda _e: self._on_staff_selected())

        edit_frame = ttk.Frame(container, style="Card.TFrame", padding=14)
        edit_frame.pack(fill="x", pady=(12, 14))

        self.selected_staff_id: int | None = None
        self.selected_staff_label_var = tk.StringVar(
            value="Select a staff member above to update their certification or hourly rate."
        )
        self.staff_cert_var = tk.StringVar()
        self.staff_rate_var = tk.StringVar()

        ttk.Label(
            edit_frame, textvariable=self.selected_staff_label_var, style="Surface.TLabel"
        ).grid(row=0, column=0, columnspan=5, sticky="w", pady=(0, 8))

        ttk.Label(edit_frame, text="Certification Title:", style="Surface.TLabel").grid(
            row=1, column=0, sticky="w", padx=(0, 6)
        )
        ttk.Entry(edit_frame, textvariable=self.staff_cert_var, width=20).grid(
            row=1, column=1, sticky="w", padx=(0, 16)
        )

        ttk.Label(edit_frame, text="Hourly Rate ($/hr):", style="Surface.TLabel").grid(
            row=1, column=2, sticky="w", padx=(0, 6)
        )
        ttk.Entry(edit_frame, textvariable=self.staff_rate_var, width=10).grid(
            row=1, column=3, sticky="w", padx=(0, 12)
        )
        ttk.Button(
            edit_frame,
            text="Save Staff Info",
            style="Primary.TButton",
            command=self._save_staff_details,
        ).grid(row=1, column=4, sticky="w")

    def refresh_staff(self) -> None:
        """Reload staff and revert edit/input fields to their initial state."""
        self.selected_staff_id = None
        self.selected_staff_label_var.set(
            "Select a staff member above to update their certification or hourly rate."
        )
        self.staff_cert_var.set("")
        self.staff_rate_var.set("")
        for item in self.staff_tree.get_children():
            self.staff_tree.delete(item)
        for idx, member in enumerate(self.db.list_staff()):
            insert_zebra_row(
                self.staff_tree,
                (
                    member["id"],
                    member["full_name"],
                    member["username"],
                    member["role"].title(),
                    member.get("certification_title") or "-",
                    f"{member['care_pay_rate']:.2f}",
                ),
                idx,
            )

    def _on_staff_selected(self) -> None:
        selection = self.staff_tree.selection()
        if not selection:
            return
        vals = self.staff_tree.item(selection[0], "values")
        self.selected_staff_id = int(vals[0])
        self.selected_staff_label_var.set(f"Editing: {vals[1]} ({vals[2]})")
        self.staff_cert_var.set("" if vals[4] == "-" else str(vals[4]))
        self.staff_rate_var.set(str(vals[5]))

    def _save_staff_details(self) -> None:
        if self.selected_staff_id is None:
            messagebox.showwarning("No Selection", "Select a staff member first.", parent=self)
            return
        try:
            updated_rate = self.db.update_user_care_rate(
                self.selected_staff_id, self.staff_rate_var.get()
            )
            updated_cert = self.db.update_user_certification(
                self.selected_staff_id, self.staff_cert_var.get()
            )
        except ValueError as exc:
            messagebox.showerror("Invalid Input", str(exc), parent=self)
            return
        self.refresh_staff()
        cert_msg = updated_cert or "None"
        messagebox.showinfo(
            "Updated",
            f"Saved certification '{cert_msg}' and hourly rate ${updated_rate:.2f}/hr.",
            parent=self,
        )

    # ------------------------------------------------------------------
    # Section 3: Client Acronyms (Privacy-Preserving Registry)
    # ------------------------------------------------------------------
    def _build_clients_view(self, container: ttk.Frame) -> None:
        ttk.Label(
            container,
            text=(
                "Medical Privacy Policy: Register four-letter client acronyms only (e.g., JOSM). "
                "Full client names and spaces are blocked."
            ),
            style="Privacy.TLabel",
        ).pack(fill="x", pady=(0, 12))

        add_bar = ttk.Frame(container, style="Surface.TFrame")
        add_bar.pack(fill="x", pady=(0, 12))
        self.new_acronym_var = tk.StringVar()

        ttk.Label(add_bar, text="New Client Acronym:", style="Surface.TLabel").pack(
            side="left", padx=(0, 8)
        )
        entry = ttk.Entry(add_bar, textvariable=self.new_acronym_var, width=18)
        entry.pack(side="left", padx=(0, 8))
        entry.bind("<Return>", lambda _e: self._add_client())
        ttk.Button(
            add_bar, text="Add Client Acronym", style="Primary.TButton", command=self._add_client
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            add_bar,
            text="Refresh",
            style="Secondary.TButton",
            command=self.refresh_clients,
        ).pack(side="right", padx=(8, 0))
        ttk.Button(
            add_bar,
            text="Toggle Active / Inactive",
            style="Secondary.TButton",
            command=self._toggle_selected_client,
        ).pack(side="right")

        columns = [
            ("id", "ID", 60, "center"),
            ("acronym", "Client Acronym", 180, "center"),
            ("status", "Status", 120, "center"),
            ("created_at", "Created (UTC)", 220, "center"),
        ]
        self.clients_tree = create_scrolled_treeview(container, columns, height=12)

    def refresh_clients(self) -> None:
        """Reload client acronyms and clear input back to initial state."""
        self.new_acronym_var.set("")
        for item in self.clients_tree.get_children():
            self.clients_tree.delete(item)
        for idx, client in enumerate(self.db.list_clients(active_only=False)):
            insert_zebra_row(
                self.clients_tree,
                (
                    client["id"],
                    client["acronym"],
                    "Active" if client["active"] else "Inactive",
                    client["created_at"],
                ),
                idx,
            )

    def _add_client(self) -> None:
        try:
            acronym = self.db.add_client_acronym(self.new_acronym_var.get())
        except ValueError as exc:
            messagebox.showerror("Invalid Acronym", str(exc), parent=self)
            return
        self.new_acronym_var.set("")
        self.refresh_clients()
        messagebox.showinfo("Client Added", f"Client acronym '{acronym}' registered.", parent=self)

    def _toggle_selected_client(self) -> None:
        selection = self.clients_tree.selection()
        if not selection:
            messagebox.showwarning("No Selection", "Select a client acronym first.", parent=self)
            return
        vals = self.clients_tree.item(selection[0], "values")
        client_id = int(vals[0])
        is_active = vals[2] == "Active"
        self.db.set_client_active(client_id, not is_active)
        self.refresh_clients()
