"""Employee portal with a Home workspace and isolated single-section views."""

from __future__ import annotations

from datetime import date
import tkinter as tk
from tkinter import messagebox, ttk

from .calculations import (
    CHOOSE_PLACEHOLDER,
    HOURS_12,
    MINUTES_STEP_5,
    PERIODS_AM_PM,
    format_time_12h,
    format_week_label,
)
from .db import Database, User
from .theme import (
    COLORS,
    FONTS,
    create_home_feature_card,
    create_metric_card,
    create_scrolled_treeview,
    insert_zebra_row,
)


class EmployeeDashboard(ttk.Frame):
    """Employee portal supporting Home navigation and single-section views."""

    def __init__(self, parent: tk.Misc, db: Database, user: User) -> None:
        super().__init__(parent)
        self.db = db
        self.user = user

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

        ttk.Label(wrapper, text="Employee Workspace", style="Hero.TLabel").pack(anchor="w")
        ttk.Label(
            wrapper,
            text="Choose a section below to submit a new time form or review your past weekly timesheets.",
            style="BgMuted.TLabel",
        ).pack(anchor="w", pady=(4, 24))

        cards = ttk.Frame(wrapper)
        cards.pack(anchor="w")

        create_home_feature_card(
            cards,
            badge="Time Logging",
            title="New Time Form",
            description="Log a client session with Client Acronym, Time In, Time Out, mileage, and notes.",
            button_text="Open New Time Form",
            command=lambda: self.open_section("new_form"),
        ).grid(row=0, column=0, sticky="nsew", padx=(0, 18))

        create_home_feature_card(
            cards,
            badge="Pay & History",
            title="Past Time Sheets",
            description="Review your weekly hours, hourly pay rate, mileage reimbursement, and gross pay.",
            button_text="Open Past Time Sheets",
            command=lambda: self.open_section("past_sheets"),
        ).grid(row=0, column=1, sticky="nsew")

    def show_home(self) -> None:
        self.section_shell.pack_forget()
        self.home_frame.pack(fill="both", expand=True)

    def open_section(self, section_key: str) -> None:
        self.home_frame.pack_forget()
        self.section_shell.pack(fill="both", expand=True)

        self.new_form_frame.pack_forget()
        self.past_sheets_frame.pack_forget()

        if section_key == "new_form":
            self.section_title_var.set("New Time Form")
            self.refresh_clients()
            self._clear_form()
            self.new_form_frame.pack(fill="both", expand=True)
        else:
            self.section_title_var.set("Past Time Sheets")
            self.refresh_past_weeks()
            self.past_sheets_frame.pack(fill="both", expand=True)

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

        self.new_form_frame = ttk.Frame(self.section_body, style="Card.TFrame", padding=24)
        self.past_sheets_frame = ttk.Frame(self.section_body, style="Card.TFrame", padding=24)

        self._build_new_form_view(self.new_form_frame)
        self._build_past_sheets_view(self.past_sheets_frame)

    # ------------------------------------------------------------------
    # Section 1: New Time Form
    # ------------------------------------------------------------------
    def _build_new_form_view(self, container: ttk.Frame) -> None:
        ttk.Label(container, text="Log Session", style="SurfaceHeading.TLabel").pack(anchor="w")
        ttk.Label(
            container,
            text=(
                "Medical Privacy Reminder: Select a client acronym only. "
                "Do not enter real patient names in any field or note."
            ),
            style="Privacy.TLabel",
        ).pack(fill="x", pady=(8, 18))

        form = ttk.Frame(container, style="Surface.TFrame")
        form.pack(fill="x", anchor="n")
        form.columnconfigure(1, weight=1)

        self.client_var = tk.StringVar(value=CHOOSE_PLACEHOLDER)
        self.date_var = tk.StringVar(value=date.today().isoformat())
        self.in_hour_var = tk.StringVar(value=CHOOSE_PLACEHOLDER)
        self.in_min_var = tk.StringVar(value=CHOOSE_PLACEHOLDER)
        self.in_ampm_var = tk.StringVar(value=CHOOSE_PLACEHOLDER)
        self.out_hour_var = tk.StringVar(value=CHOOSE_PLACEHOLDER)
        self.out_min_var = tk.StringVar(value=CHOOSE_PLACEHOLDER)
        self.out_ampm_var = tk.StringVar(value=CHOOSE_PLACEHOLDER)
        self.drive_miles_var = tk.StringVar(value="0")
        self.form_feedback_var = tk.StringVar()

        ttk.Label(form, text="Client Acronym *", style="Surface.TLabel").grid(
            row=0, column=0, sticky="w", pady=7, padx=(0, 16)
        )
        self.client_combo = ttk.Combobox(
            form, textvariable=self.client_var, state="readonly", width=22
        )
        self.client_combo.grid(row=0, column=1, sticky="w", pady=7)

        ttk.Label(form, text="Session Date (YYYY-MM-DD) *", style="Surface.TLabel").grid(
            row=1, column=0, sticky="w", pady=7, padx=(0, 16)
        )
        ttk.Entry(form, textvariable=self.date_var, width=20).grid(
            row=1, column=1, sticky="w", pady=7
        )

        ttk.Label(form, text="Time In *", style="Surface.TLabel").grid(
            row=2, column=0, sticky="w", pady=7, padx=(0, 16)
        )
        self._build_time_picker(
            form,
            row=2,
            hour_var=self.in_hour_var,
            min_var=self.in_min_var,
            ampm_var=self.in_ampm_var,
        )

        ttk.Label(form, text="Time Out *", style="Surface.TLabel").grid(
            row=3, column=0, sticky="w", pady=7, padx=(0, 16)
        )
        self._build_time_picker(
            form,
            row=3,
            hour_var=self.out_hour_var,
            min_var=self.out_min_var,
            ampm_var=self.out_ampm_var,
        )

        ttk.Label(form, text="Drive Mileage (Miles) *", style="Surface.TLabel").grid(
            row=4, column=0, sticky="w", pady=7, padx=(0, 16)
        )
        ttk.Entry(form, textvariable=self.drive_miles_var, width=20).grid(
            row=4, column=1, sticky="w", pady=7
        )

        ttk.Label(form, text="Session Notes", style="Surface.TLabel").grid(
            row=5, column=0, sticky="nw", pady=7, padx=(0, 16)
        )
        self.notes_text = tk.Text(
            form,
            height=5,
            width=54,
            font=FONTS["body"],
            relief="solid",
            borderwidth=1,
            wrap="word",
        )
        self.notes_text.grid(row=5, column=1, sticky="w", pady=7)

        btn_row = ttk.Frame(form, style="Surface.TFrame")
        btn_row.grid(row=6, column=1, sticky="w", pady=(12, 6))
        ttk.Button(
            btn_row,
            text="Submit Time Form",
            style="Primary.TButton",
            command=self._submit_form,
        ).pack(side="left")
        ttk.Button(
            btn_row,
            text="Clear",
            style="Secondary.TButton",
            command=self._clear_form,
        ).pack(side="left", padx=(8, 0))

        self.feedback_label = ttk.Label(
            form,
            textvariable=self.form_feedback_var,
            background=COLORS["surface"],
            foreground=COLORS["success"],
            font=FONTS["body_bold"],
            wraplength=520,
        )
        self.feedback_label.grid(row=7, column=1, sticky="w", pady=(8, 0))

    def _build_time_picker(
        self,
        parent: ttk.Frame,
        *,
        row: int,
        hour_var: tk.StringVar,
        min_var: tk.StringVar,
        ampm_var: tk.StringVar,
    ) -> None:
        box = ttk.Frame(parent, style="Surface.TFrame")
        box.grid(row=row, column=1, sticky="w", pady=7)

        ttk.Combobox(
            box,
            textvariable=hour_var,
            values=[CHOOSE_PLACEHOLDER, *HOURS_12],
            state="readonly",
            width=8,
        ).pack(side="left")
        ttk.Label(box, text=":", style="Surface.TLabel").pack(side="left", padx=4)
        ttk.Combobox(
            box,
            textvariable=min_var,
            values=[CHOOSE_PLACEHOLDER, *MINUTES_STEP_5],
            state="readonly",
            width=8,
        ).pack(side="left")
        ttk.Combobox(
            box,
            textvariable=ampm_var,
            values=[CHOOSE_PLACEHOLDER, *PERIODS_AM_PM],
            state="readonly",
            width=8,
        ).pack(side="left", padx=(8, 0))

    def refresh_clients(self) -> None:
        clients = [c["acronym"] for c in self.db.list_clients(active_only=True)]
        values = [CHOOSE_PLACEHOLDER, *clients]
        self.client_combo["values"] = values
        if self.client_var.get() not in values:
            self.client_var.set(CHOOSE_PLACEHOLDER)

    def _clear_form(self) -> None:
        self.client_var.set(CHOOSE_PLACEHOLDER)
        self.date_var.set(date.today().isoformat())
        self.in_hour_var.set(CHOOSE_PLACEHOLDER)
        self.in_min_var.set(CHOOSE_PLACEHOLDER)
        self.in_ampm_var.set(CHOOSE_PLACEHOLDER)
        self.out_hour_var.set(CHOOSE_PLACEHOLDER)
        self.out_min_var.set(CHOOSE_PLACEHOLDER)
        self.out_ampm_var.set(CHOOSE_PLACEHOLDER)
        self.drive_miles_var.set("0")
        self.notes_text.delete("1.0", "end")
        self.form_feedback_var.set("")

    def _submit_form(self) -> None:
        self.form_feedback_var.set("")
        if self.client_var.get() == CHOOSE_PLACEHOLDER:
            self.feedback_label.configure(foreground=COLORS["danger"])
            self.form_feedback_var.set("Please choose a client acronym before submitting.")
            return

        try:
            time_in = format_time_12h(
                self.in_hour_var.get(), self.in_min_var.get(), self.in_ampm_var.get(), "Time In"
            )
            time_out = format_time_12h(
                self.out_hour_var.get(),
                self.out_min_var.get(),
                self.out_ampm_var.get(),
                "Time Out",
            )
            notes = self.notes_text.get("1.0", "end").strip()
            entry = self.db.submit_time_entry(
                user_id=self.user.id,
                client_acronym=self.client_var.get(),
                work_date=self.date_var.get(),
                time_in=time_in,
                time_out=time_out,
                drive_miles=self.drive_miles_var.get(),
                notes=notes,
            )
        except ValueError as exc:
            self.feedback_label.configure(foreground=COLORS["danger"])
            self.form_feedback_var.set(str(exc))
            return

        week_label = format_week_label(entry["week_start"])
        self._clear_form()
        self.feedback_label.configure(foreground=COLORS["success"])
        self.form_feedback_var.set(
            f"Confirmation: Time form submitted for {entry['client_acronym']} "
            f"({entry['care_hours']:.2f} hrs, {week_label})."
        )
        messagebox.showinfo(
            "Form Submitted",
            f"Your time form has been submitted ({entry['care_hours']:.2f} hrs) and added to:\n{week_label}",
            parent=self,
        )

    # ------------------------------------------------------------------
    # Section 2: Past Time Sheets (Strictly Own Data)
    # ------------------------------------------------------------------
    def _build_past_sheets_view(self, container: ttk.Frame) -> None:
        top = ttk.Frame(container, style="Surface.TFrame")
        top.pack(fill="x", pady=(0, 14))

        ttk.Label(top, text="Select Week:", style="SurfaceHeading.TLabel").pack(side="left")
        self.week_label_to_key: dict[str, str] = {}
        self.selected_week_var = tk.StringVar(value=CHOOSE_PLACEHOLDER)
        self.week_combo = ttk.Combobox(
            top, textvariable=self.selected_week_var, state="readonly", width=44
        )
        self.week_combo.pack(side="left", padx=(10, 8))
        self.week_combo.bind("<<ComboboxSelected>>", lambda _e: self._load_selected_week())
        ttk.Button(
            top,
            text="Refresh",
            style="Secondary.TButton",
            command=self.refresh_past_weeks,
        ).pack(side="left")

        cards = ttk.Frame(container, style="Surface.TFrame")
        cards.pack(fill="x", pady=(0, 16))
        for idx in range(4):
            cards.columnconfigure(idx, weight=1)

        self.var_time_total = tk.StringVar(value="0.00 hrs")
        self.var_miles = tk.StringVar(value="0.00 mi")
        self.var_hourly_rate = tk.StringVar(value="$0.00/hr")
        self.var_gross = tk.StringVar(value="$0.00")

        create_metric_card(cards, "Time In/Out", self.var_time_total).grid(
            row=0, column=0, sticky="ew", padx=(0, 10)
        )
        create_metric_card(cards, "Drive Mileage", self.var_miles).grid(
            row=0, column=1, sticky="ew", padx=(0, 10)
        )
        create_metric_card(cards, "Hourly Rate", self.var_hourly_rate).grid(
            row=0, column=2, sticky="ew", padx=(0, 10)
        )
        create_metric_card(cards, "Calculated Gross Pay", self.var_gross).grid(
            row=0, column=3, sticky="ew"
        )

        columns = [
            ("work_date", "Date", 105, "center"),
            ("client_acronym", "Client Acronym", 120, "center"),
            ("time_window", "Time In/Out", 165, "center"),
            ("care_hours", "Total Hrs", 90, "e"),
            ("drive_miles", "Drive Miles", 95, "e"),
            ("notes", "Session Notes", 310, "w"),
        ]
        self.past_tree = create_scrolled_treeview(container, columns, height=12)

    def refresh_past_weeks(self) -> None:
        """Reload weeks from DB and revert view back to its initial Choose state."""
        fresh_user = self.db.get_user_by_id(self.user.id)
        if fresh_user:
            self.user = fresh_user

        weeks = self.db.get_employee_weeks(self.user.id)
        self.week_label_to_key = {format_week_label(w): w for w in weeks}
        self.week_combo["values"] = [CHOOSE_PLACEHOLDER, *self.week_label_to_key.keys()]
        self.selected_week_var.set(CHOOSE_PLACEHOLDER)
        self._clear_past_sheet_view()

    def _clear_past_sheet_view(self) -> None:
        self.var_time_total.set("0.00 hrs")
        self.var_miles.set("0.00 mi")
        self.var_hourly_rate.set(f"${self.user.care_pay_rate:.2f}/hr")
        self.var_gross.set("$0.00")
        for item in self.past_tree.get_children():
            self.past_tree.delete(item)

    def _load_selected_week(self) -> None:
        label = self.selected_week_var.get()
        if label == CHOOSE_PLACEHOLDER:
            self._clear_past_sheet_view()
            return

        week_start = self.week_label_to_key.get(label)
        if not week_start:
            self._clear_past_sheet_view()
            return

        sheet = self.db.get_employee_week_sheet(self.user.id, week_start)
        self.var_time_total.set(f"{sheet['total_care_hours']:.2f} hrs")
        self.var_miles.set(f"{sheet['total_miles']:.2f} mi")
        self.var_hourly_rate.set(f"${sheet['care_pay_rate']:.2f}/hr")
        self.var_gross.set(f"${sheet['gross_pay']:.2f}")

        for item in self.past_tree.get_children():
            self.past_tree.delete(item)
        for idx, entry in enumerate(sheet["entries"]):
            window = (
                f"{entry['time_in']} - {entry['time_out']}"
                if entry["time_in"] and entry["time_out"]
                else "-"
            )
            insert_zebra_row(
                self.past_tree,
                (
                    entry["work_date"],
                    entry["client_acronym"],
                    window,
                    f"{entry['care_hours']:.2f}",
                    f"{entry['drive_miles']:.2f}",
                    entry["notes"],
                ),
                idx,
            )
