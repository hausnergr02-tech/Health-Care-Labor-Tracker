"""Desktop entry point for In-Home Care Time Tracker."""

from __future__ import annotations

import os
from pathlib import Path
import tkinter as tk
from tkinter import ttk

from care_tracker.db import Database, User
from care_tracker.theme import apply_theme
from care_tracker.ui_employee import EmployeeDashboard
from care_tracker.ui_login import LoginView
from care_tracker.ui_manager import ManagerDashboard


class CareTrackerApp(tk.Tk):
    """Main application window coordinating authentication and role dashboards."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        super().__init__()
        self.title("In-Home Care Time Tracker")
        self.geometry("1120x740")
        self.minsize(960, 640)

        apply_theme(self)

        default_db = Path(__file__).resolve().parent / "data" / "care_tracker.db"
        resolved_db = Path(db_path or os.environ.get("CARE_TRACKER_DB") or default_db)
        self.db = Database(resolved_db)

        self._active_view: tk.Widget | None = None
        self.show_login()

    def _replace_view(self, widget: tk.Widget) -> None:
        if self._active_view is not None:
            self._active_view.destroy()
        self._active_view = widget
        self._active_view.pack(fill="both", expand=True)

    def show_login(self) -> None:
        view = LoginView(self, self.db, on_login_success=self.show_dashboard)
        self._replace_view(view)

    def show_dashboard(self, user: User) -> None:
        container = ttk.Frame(self)

        header = ttk.Frame(container, style="Header.TFrame", padding=(20, 14))
        header.pack(fill="x")

        title_box = ttk.Frame(header, style="Header.TFrame")
        title_box.pack(side="left", fill="x", expand=True)
        ttk.Label(
            title_box,
            text=f"Welcome, {user.full_name}.",
            style="Header.TLabel",
        ).pack(anchor="w")
        ttk.Label(
            title_box,
            text=f"Signed in as {user.role.title()} (@{user.username})",
            style="HeaderSub.TLabel",
        ).pack(anchor="w")

        ttk.Button(
            header,
            text="Sign Out",
            style="Secondary.TButton",
            command=self.show_login,
        ).pack(side="right")

        if user.role == "manager":
            body: ttk.Frame = ManagerDashboard(container, self.db, user)
        else:
            body = EmployeeDashboard(container, self.db, user)
        body.pack(fill="both", expand=True)

        self._replace_view(container)


def main() -> None:
    app = CareTrackerApp()
    app.mainloop()


if __name__ == "__main__":
    main()
