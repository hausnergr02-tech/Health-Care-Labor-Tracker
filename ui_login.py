"""Login, Create Account, and Password Recovery views."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable

from .auth import SECURITY_QUESTIONS
from .calculations import CHOOSE_PLACEHOLDER
from .db import Database, User
from .theme import COLORS, FONTS


def _create_password_toggle_row(
    parent: tk.Misc,
    variable: tk.StringVar,
    *,
    width: int = 30,
    on_enter: Callable[[], None] | None = None,
) -> tuple[ttk.Frame, ttk.Entry]:
    """Create a password entry paired with a View/Hide toggle button."""
    row = ttk.Frame(parent, style="Surface.TFrame")
    entry = ttk.Entry(row, textvariable=variable, show="*", width=width)
    entry.pack(side="left", fill="x", expand=True)

    if on_enter is not None:
        entry.bind("<Return>", lambda _e: on_enter())

    btn_text = tk.StringVar(value="View")

    def toggle() -> None:
        if entry.cget("show") == "*":
            entry.configure(show="")
            btn_text.set("Hide")
        else:
            entry.configure(show="*")
            btn_text.set("View")

    ttk.Button(
        row,
        textvariable=btn_text,
        style="Secondary.TButton",
        width=6,
        command=toggle,
    ).pack(side="left", padx=(6, 0))
    return row, entry


class LoginView(ttk.Frame):
    """Centered authentication card with Login, Create Account, and Password Recovery."""

    def __init__(
        self,
        parent: tk.Misc,
        db: Database,
        on_login_success: Callable[[User], None],
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.on_login_success = on_login_success

        self.username_var = tk.StringVar()
        self.password_var = tk.StringVar()
        self.status_var = tk.StringVar()

        self._build_ui()

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        card = ttk.Frame(self, style="Card.TFrame", padding=34)
        card.grid(row=0, column=0, padx=24, pady=24)

        ttk.Label(
            card,
            text="Health Care Staff Portal",
            background=COLORS["surface"],
            foreground=COLORS["text"],
            font=FONTS["title"],
        ).grid(row=0, column=0, columnspan=2, sticky="w")

        ttk.Label(
            card,
            text="Sign in with your organization account to log or review weekly care hours.",
            style="Muted.TLabel",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 20))

        ttk.Label(card, text="Username", style="Surface.TLabel").grid(
            row=2, column=0, sticky="w", pady=(0, 4)
        )
        username_entry = ttk.Entry(card, textvariable=self.username_var, width=38)
        username_entry.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        username_entry.bind("<Return>", lambda _e: self._handle_login())
        username_entry.focus_set()

        ttk.Label(card, text="Password", style="Surface.TLabel").grid(
            row=4, column=0, sticky="w", pady=(0, 4)
        )
        pw_row, _ = _create_password_toggle_row(
            card,
            self.password_var,
            width=30,
            on_enter=self._handle_login,
        )
        pw_row.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(0, 8))

        self.status_label = ttk.Label(
            card,
            textvariable=self.status_var,
            background=COLORS["surface"],
            foreground=COLORS["danger"],
            font=FONTS["small"],
            wraplength=340,
        )
        self.status_label.grid(row=6, column=0, columnspan=2, sticky="w", pady=(0, 10))

        ttk.Button(
            card,
            text="Log In",
            style="Primary.TButton",
            command=self._handle_login,
        ).grid(row=7, column=0, columnspan=2, sticky="ew", pady=(0, 14))

        actions = ttk.Frame(card, style="Surface.TFrame")
        actions.grid(row=8, column=0, columnspan=2, sticky="ew")
        actions.columnconfigure(0, weight=1)
        actions.columnconfigure(1, weight=1)

        ttk.Button(
            actions,
            text="Create Account",
            style="Secondary.TButton",
            command=self._open_register_dialog,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 6))

        ttk.Button(
            actions,
            text="Forgot Password?",
            style="Secondary.TButton",
            command=self._open_recovery_dialog,
        ).grid(row=0, column=1, sticky="ew", padx=(6, 0))

    def _handle_login(self) -> None:
        self.status_var.set("")
        user = self.db.authenticate(self.username_var.get(), self.password_var.get())
        if user is None:
            self.status_var.set("Invalid username or password. Please try again.")
            return
        self.password_var.set("")
        self.on_login_success(user)

    def _open_register_dialog(self) -> None:
        RegisterDialog(self, self.db, on_created=self._prefill_username)

    def _open_recovery_dialog(self) -> None:
        PasswordRecoveryDialog(self, self.db, initial_username=self.username_var.get())

    def _prefill_username(self, username: str) -> None:
        self.username_var.set(username)
        self.password_var.set("")
        self.status_var.set("")


class RegisterDialog(tk.Toplevel):
    """Modal dialog for creating an Employee or Manager account."""

    def __init__(
        self,
        parent: tk.Misc,
        db: Database,
        on_created: Callable[[str], None],
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.on_created = on_created

        self.title("Create Account")
        self.resizable(False, False)
        self.configure(background=COLORS["surface"])
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        self.full_name_var = tk.StringVar()
        self.username_var = tk.StringVar()
        self.password_var = tk.StringVar()
        self.confirm_var = tk.StringVar()
        self.role_var = tk.StringVar(value="employee")
        self.cert_title_var = tk.StringVar()
        self.manager_code_var = tk.StringVar()
        self.question_var = tk.StringVar(value=CHOOSE_PLACEHOLDER)
        self.answer_var = tk.StringVar()
        self.error_var = tk.StringVar()

        self._build_ui()

    def _build_ui(self) -> None:
        frame = ttk.Frame(self, style="Surface.TFrame", padding=24)
        frame.pack(fill="both", expand=True)

        ttk.Label(frame, text="Create New Account", style="SurfaceHeading.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 14)
        )

        ttk.Label(frame, text="Full Name", style="Surface.TLabel").grid(
            row=1, column=0, sticky="w", pady=5, padx=(0, 14)
        )
        ttk.Entry(frame, textvariable=self.full_name_var, width=34).grid(
            row=1, column=1, sticky="ew", pady=5
        )

        ttk.Label(frame, text="Username (no spaces)", style="Surface.TLabel").grid(
            row=2, column=0, sticky="w", pady=5, padx=(0, 14)
        )
        ttk.Entry(frame, textvariable=self.username_var, width=34).grid(
            row=2, column=1, sticky="ew", pady=5
        )

        ttk.Label(frame, text="Password (min 6 chars)", style="Surface.TLabel").grid(
            row=3, column=0, sticky="w", pady=5, padx=(0, 14)
        )
        pw_row, _ = _create_password_toggle_row(frame, self.password_var, width=26)
        pw_row.grid(row=3, column=1, sticky="ew", pady=5)

        ttk.Label(frame, text="Confirm Password", style="Surface.TLabel").grid(
            row=4, column=0, sticky="w", pady=5, padx=(0, 14)
        )
        confirm_row, _ = _create_password_toggle_row(frame, self.confirm_var, width=26)
        confirm_row.grid(row=4, column=1, sticky="ew", pady=5)

        ttk.Label(frame, text="Account Role", style="Surface.TLabel").grid(
            row=5, column=0, sticky="w", pady=5
        )
        role_box = ttk.Frame(frame, style="Surface.TFrame")
        role_box.grid(row=5, column=1, sticky="w", pady=5)
        ttk.Radiobutton(
            role_box,
            text="Employee",
            value="employee",
            variable=self.role_var,
            command=self._toggle_manager_code,
        ).pack(side="left", padx=(0, 14))
        ttk.Radiobutton(
            role_box,
            text="Manager",
            value="manager",
            variable=self.role_var,
            command=self._toggle_manager_code,
        ).pack(side="left")

        self.code_label = ttk.Label(frame, text="Manager Access Code", style="Surface.TLabel")
        self.code_row_frame, _ = _create_password_toggle_row(
            frame, self.manager_code_var, width=26
        )
        self.code_row = 6

        ttk.Label(frame, text="Certification Title (optional)", style="Surface.TLabel").grid(
            row=7, column=0, sticky="w", pady=5
        )
        ttk.Entry(frame, textvariable=self.cert_title_var, width=34).grid(
            row=7, column=1, sticky="ew", pady=5
        )

        ttk.Label(frame, text="Security Question", style="Surface.TLabel").grid(
            row=8, column=0, sticky="w", pady=5
        )
        ttk.Combobox(
            frame,
            textvariable=self.question_var,
            values=[CHOOSE_PLACEHOLDER, *SECURITY_QUESTIONS],
            state="readonly",
            width=32,
        ).grid(row=8, column=1, sticky="ew", pady=5)

        ttk.Label(frame, text="Security Answer", style="Surface.TLabel").grid(
            row=9, column=0, sticky="w", pady=5
        )
        ttk.Entry(frame, textvariable=self.answer_var, width=34).grid(
            row=9, column=1, sticky="ew", pady=5
        )

        ttk.Label(
            frame,
            textvariable=self.error_var,
            background=COLORS["surface"],
            foreground=COLORS["danger"],
            font=FONTS["small"],
            wraplength=380,
        ).grid(row=10, column=0, columnspan=2, sticky="w", pady=(8, 8))

        btns = ttk.Frame(frame, style="Surface.TFrame")
        btns.grid(row=11, column=0, columnspan=2, sticky="e", pady=(6, 0))
        ttk.Button(btns, text="Cancel", style="Secondary.TButton", command=self.destroy).pack(
            side="left", padx=(0, 8)
        )
        ttk.Button(
            btns, text="Create Account", style="Primary.TButton", command=self._submit
        ).pack(side="left")

        self._toggle_manager_code()

    def _toggle_manager_code(self) -> None:
        if self.role_var.get() == "manager":
            self.code_label.grid(row=self.code_row, column=0, sticky="w", pady=5, padx=(0, 14))
            self.code_row_frame.grid(row=self.code_row, column=1, sticky="ew", pady=5)
        else:
            self.code_label.grid_forget()
            self.code_row_frame.grid_forget()

    def _submit(self) -> None:
        self.error_var.set("")
        if self.password_var.get() != self.confirm_var.get():
            self.error_var.set("Passwords do not match.")
            return
        if self.question_var.get() == CHOOSE_PLACEHOLDER:
            self.error_var.set("Please choose a security question.")
            return

        try:
            user = self.db.create_user(
                username=self.username_var.get(),
                full_name=self.full_name_var.get(),
                password=self.password_var.get(),
                role=self.role_var.get(),
                security_question=self.question_var.get(),
                security_answer=self.answer_var.get(),
                manager_access_code=self.manager_code_var.get(),
                certification_title=self.cert_title_var.get(),
            )
        except ValueError as exc:
            self.error_var.set(str(exc))
            return

        messagebox.showinfo(
            "Account Created",
            f"Account '{user.username}' ({user.role.title()}) was created. You can now log in.",
            parent=self,
        )
        self.on_created(user.username)
        self.destroy()


class PasswordRecoveryDialog(tk.Toplevel):
    """Two-step security-question password reset dialog."""

    def __init__(self, parent: tk.Misc, db: Database, initial_username: str = "") -> None:
        super().__init__(parent)
        self.db = db
        self.title("Password Recovery")
        self.resizable(False, False)
        self.configure(background=COLORS["surface"])
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        self.username_var = tk.StringVar(value=initial_username.strip())
        self.question_var = tk.StringVar(value="Enter your username and click 'Find Account'.")
        self.answer_var = tk.StringVar()
        self.new_password_var = tk.StringVar()
        self.confirm_password_var = tk.StringVar()
        self.error_var = tk.StringVar()
        self._account_found = False

        self._build_ui()
        if self.username_var.get():
            self._lookup_account()

    def _build_ui(self) -> None:
        frame = ttk.Frame(self, style="Surface.TFrame", padding=24)
        frame.pack(fill="both", expand=True)

        ttk.Label(frame, text="Recover Forgotten Password", style="SurfaceHeading.TLabel").grid(
            row=0, column=0, columnspan=3, sticky="w", pady=(0, 14)
        )

        ttk.Label(frame, text="Username", style="Surface.TLabel").grid(
            row=1, column=0, sticky="w", pady=5, padx=(0, 10)
        )
        ttk.Entry(frame, textvariable=self.username_var, width=24).grid(
            row=1, column=1, sticky="ew", pady=5
        )
        ttk.Button(
            frame, text="Find Account", style="Secondary.TButton", command=self._lookup_account
        ).grid(row=1, column=2, padx=(8, 0), pady=5)

        ttk.Label(frame, text="Security Question", style="Surface.TLabel").grid(
            row=2, column=0, sticky="w", pady=6
        )
        ttk.Label(
            frame,
            textvariable=self.question_var,
            style="Muted.TLabel",
            wraplength=290,
        ).grid(row=2, column=1, columnspan=2, sticky="w", pady=6)

        ttk.Label(frame, text="Your Answer", style="Surface.TLabel").grid(
            row=3, column=0, sticky="w", pady=5
        )
        self.answer_entry = ttk.Entry(frame, textvariable=self.answer_var, width=32)
        self.answer_entry.grid(row=3, column=1, columnspan=2, sticky="ew", pady=5)

        ttk.Label(frame, text="New Password", style="Surface.TLabel").grid(
            row=4, column=0, sticky="w", pady=5
        )
        new_pw_row, self.new_pw_entry = _create_password_toggle_row(
            frame, self.new_password_var, width=24
        )
        new_pw_row.grid(row=4, column=1, columnspan=2, sticky="ew", pady=5)

        ttk.Label(frame, text="Confirm Password", style="Surface.TLabel").grid(
            row=5, column=0, sticky="w", pady=5
        )
        confirm_pw_row, self.confirm_pw_entry = _create_password_toggle_row(
            frame, self.confirm_password_var, width=24
        )
        confirm_pw_row.grid(row=5, column=1, columnspan=2, sticky="ew", pady=5)

        ttk.Label(
            frame,
            textvariable=self.error_var,
            background=COLORS["surface"],
            foreground=COLORS["danger"],
            font=FONTS["small"],
            wraplength=370,
        ).grid(row=6, column=0, columnspan=3, sticky="w", pady=(8, 6))

        btns = ttk.Frame(frame, style="Surface.TFrame")
        btns.grid(row=7, column=0, columnspan=3, sticky="e", pady=(6, 0))
        ttk.Button(btns, text="Cancel", style="Secondary.TButton", command=self.destroy).pack(
            side="left", padx=(0, 8)
        )
        self.reset_btn = ttk.Button(
            btns, text="Reset Password", style="Primary.TButton", command=self._reset_password
        )
        self.reset_btn.pack(side="left")

        self._set_reset_fields_enabled(False)

    def _set_reset_fields_enabled(self, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        self.answer_entry.configure(state=state)
        self.new_pw_entry.configure(state=state)
        self.confirm_pw_entry.configure(state=state)
        self.reset_btn.configure(state=state)

    def _lookup_account(self) -> None:
        self.error_var.set("")
        question = self.db.get_security_question(self.username_var.get())
        if question is None:
            self._account_found = False
            self.question_var.set("Account not found.")
            self._set_reset_fields_enabled(False)
            return
        self._account_found = True
        self.question_var.set(question)
        self._set_reset_fields_enabled(True)
        self.answer_entry.focus_set()

    def _reset_password(self) -> None:
        self.error_var.set("")
        if not self._account_found:
            self.error_var.set("Please look up a valid account first.")
            return
        if self.new_password_var.get() != self.confirm_password_var.get():
            self.error_var.set("New passwords do not match.")
            return
        try:
            self.db.reset_password(
                self.username_var.get(),
                self.answer_var.get(),
                self.new_password_var.get(),
            )
        except ValueError as exc:
            self.error_var.set(str(exc))
            return

        messagebox.showinfo(
            "Password Reset",
            "Your password has been updated. You can now log in with your new password.",
            parent=self,
        )
        self.destroy()
