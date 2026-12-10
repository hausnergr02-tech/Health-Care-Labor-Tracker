"""Modern Tkinter theme, styling, and reusable UI widgets."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable, Sequence

COLORS = {
    "bg": "#F1F5F9",
    "surface": "#FFFFFF",
    "surface_alt": "#F8FAFC",
    "header": "#0F172A",
    "primary": "#0D9488",
    "primary_dark": "#0F766E",
    "primary_soft": "#CCFBF1",
    "text": "#0F172A",
    "muted": "#64748B",
    "border": "#CBD5E1",
    "success": "#15803D",
    "danger": "#DC2626",
    "warning_bg": "#FEF3C7",
    "warning_fg": "#92400E",
    "row_alt": "#F8FAFC",
}

FONTS = {
    "hero": ("Segoe UI", 20, "bold"),
    "title": ("Segoe UI", 17, "bold"),
    "subtitle": ("Segoe UI", 11),
    "heading": ("Segoe UI", 13, "bold"),
    "body": ("Segoe UI", 10),
    "body_bold": ("Segoe UI", 10, "bold"),
    "small": ("Segoe UI", 9),
    "metric": ("Segoe UI", 16, "bold"),
}


def apply_theme(root: tk.Misc) -> ttk.Style:
    """Configure a modern, high-contrast ttk theme on the root window."""
    style = ttk.Style(root)
    if "clam" in style.theme_names():
        style.theme_use("clam")

    root.configure(background=COLORS["bg"])
    style.configure(".", font=FONTS["body"], background=COLORS["bg"], foreground=COLORS["text"])
    style.configure("TFrame", background=COLORS["bg"])
    style.configure("Surface.TFrame", background=COLORS["surface"])
    style.configure(
        "Card.TFrame",
        background=COLORS["surface"],
        relief="solid",
        borderwidth=1,
    )
    style.configure("Header.TFrame", background=COLORS["header"])
    style.configure(
        "Header.TLabel",
        background=COLORS["header"],
        foreground="#FFFFFF",
        font=FONTS["title"],
    )
    style.configure(
        "HeaderSub.TLabel",
        background=COLORS["header"],
        foreground="#94A3B8",
        font=FONTS["small"],
    )
    style.configure("Surface.TLabel", background=COLORS["surface"], foreground=COLORS["text"])
    style.configure(
        "SurfaceHeading.TLabel",
        background=COLORS["surface"],
        foreground=COLORS["text"],
        font=FONTS["heading"],
    )
    style.configure(
        "Hero.TLabel",
        background=COLORS["bg"],
        foreground=COLORS["text"],
        font=FONTS["hero"],
    )
    style.configure(
        "BgMuted.TLabel",
        background=COLORS["bg"],
        foreground=COLORS["muted"],
        font=FONTS["body"],
    )
    style.configure(
        "Muted.TLabel",
        background=COLORS["surface"],
        foreground=COLORS["muted"],
        font=FONTS["small"],
    )
    style.configure(
        "Privacy.TLabel",
        background=COLORS["warning_bg"],
        foreground=COLORS["warning_fg"],
        font=FONTS["small"],
        padding=(12, 8),
    )
    style.configure(
        "Primary.TButton",
        background=COLORS["primary"],
        foreground="#FFFFFF",
        font=FONTS["body_bold"],
        padding=(16, 8),
        borderwidth=0,
    )
    style.map(
        "Primary.TButton",
        background=[
            ("disabled", "#94A3B8"),
            ("active", COLORS["primary_dark"]),
            ("pressed", COLORS["primary_dark"]),
        ],
    )
    style.configure(
        "Secondary.TButton",
        background="#E2E8F0",
        foreground=COLORS["text"],
        font=FONTS["body_bold"],
        padding=(14, 7),
        borderwidth=0,
    )
    style.map(
        "Secondary.TButton",
        background=[("active", "#CBD5E1"), ("pressed", "#CBD5E1")],
    )
    style.configure(
        "TEntry",
        padding=(8, 6),
        fieldbackground=COLORS["surface"],
    )
    style.configure(
        "TCombobox",
        padding=(8, 6),
        fieldbackground=COLORS["surface"],
    )
    style.configure(
        "TNotebook",
        background=COLORS["bg"],
        tabmargins=[2, 6, 2, 0],
        borderwidth=0,
    )
    style.configure(
        "TNotebook.Tab",
        padding=(18, 9),
        font=FONTS["body_bold"],
        background="#E2E8F0",
        foreground=COLORS["muted"],
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", COLORS["surface"]), ("active", "#F8FAFC")],
        foreground=[("selected", COLORS["primary_dark"]), ("active", COLORS["text"])],
    )
    style.configure(
        "Treeview",
        background=COLORS["surface"],
        fieldbackground=COLORS["surface"],
        foreground=COLORS["text"],
        rowheight=30,
        font=FONTS["body"],
        borderwidth=1,
    )
    style.configure(
        "Treeview.Heading",
        background="#E2E8F0",
        foreground=COLORS["text"],
        font=FONTS["body_bold"],
        padding=(8, 6),
        relief="flat",
    )
    style.map("Treeview", background=[("selected", COLORS["primary_soft"])], foreground=[("selected", COLORS["text"])])
    return style


def create_scrolled_treeview(
    parent: tk.Misc,
    columns: Sequence[tuple[str, str, int, str]],
    *,
    height: int = 12,
) -> ttk.Treeview:
    """Create a Treeview with alternating row tags and vertical/horizontal scrollbars."""
    container = ttk.Frame(parent, style="Surface.TFrame")
    container.pack(fill="both", expand=True)

    col_ids = [col[0] for col in columns]
    tree = ttk.Treeview(container, columns=col_ids, show="headings", height=height)
    tree.tag_configure("odd", background=COLORS["row_alt"])
    tree.tag_configure("even", background=COLORS["surface"])
    tree.tag_configure("total", background=COLORS["primary_soft"], font=FONTS["body_bold"])

    for col_id, heading, width, anchor in columns:
        tree.heading(col_id, text=heading)
        tree.column(col_id, width=width, minwidth=max(60, width // 2), anchor=anchor)

    y_scroll = ttk.Scrollbar(container, orient="vertical", command=tree.yview)
    x_scroll = ttk.Scrollbar(container, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

    tree.grid(row=0, column=0, sticky="nsew")
    y_scroll.grid(row=0, column=1, sticky="ns")
    x_scroll.grid(row=1, column=0, sticky="ew")
    container.grid_rowconfigure(0, weight=1)
    container.grid_columnconfigure(0, weight=1)
    return tree


def insert_zebra_row(tree: ttk.Treeview, values: Sequence[object], index: int, *, is_total: bool = False) -> None:
    """Insert a row with zebra striping or total highlight."""
    tag = "total" if is_total else ("odd" if index % 2 else "even")
    tree.insert("", "end", values=tuple(values), tags=(tag,))


def create_metric_card(parent: tk.Misc, title: str, variable: tk.StringVar) -> ttk.Frame:
    """Create a modern KPI summary card bound to a StringVar."""
    card = ttk.Frame(parent, style="Card.TFrame", padding=(14, 10))
    ttk.Label(card, text=title, style="Muted.TLabel").pack(anchor="w")
    ttk.Label(
        card,
        textvariable=variable,
        background=COLORS["surface"],
        foreground=COLORS["primary_dark"],
        font=FONTS["metric"],
    ).pack(anchor="w", pady=(3, 0))
    return card


def create_home_feature_card(
    parent: tk.Misc,
    *,
    badge: str,
    title: str,
    description: str,
    button_text: str,
    command: Callable[[], None],
) -> ttk.Frame:
    """Create a modern home-screen navigation card."""
    card = ttk.Frame(parent, style="Card.TFrame", padding=22)

    badge_lbl = tk.Label(
        card,
        text=badge.upper(),
        bg=COLORS["primary_soft"],
        fg=COLORS["primary_dark"],
        font=FONTS["small"],
        padx=8,
        pady=3,
    )
    badge_lbl.pack(anchor="w", pady=(0, 10))

    ttk.Label(card, text=title, style="SurfaceHeading.TLabel").pack(anchor="w")
    ttk.Label(
        card,
        text=description,
        style="Muted.TLabel",
        wraplength=250,
    ).pack(anchor="w", pady=(6, 16), fill="x")

    ttk.Button(
        card,
        text=button_text,
        style="Primary.TButton",
        command=command,
    ).pack(anchor="w")

    return card
