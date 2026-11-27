"""Collapsible navigation sidebar."""
from __future__ import annotations

from typing import Callable, Dict

import customtkinter as ctk

from components.glyphs import glyph
from components.graphics import logo_image
from components.ui import font
from config import settings as S

NAV_ITEMS = (
    ("dashboard", "Dashboard", "home"),
    ("favorites", "Favorites", "star"),
    ("history", "Search History", "clock"),
    ("whistory", "Weather History", "chart"),
    ("settings", "Settings", "gear"),
)

EXPANDED_W, COLLAPSED_W = 248, 84


class Sidebar(ctk.CTkFrame):
    def __init__(self, parent, colors: dict, on_navigate: Callable[[str], None],
                 on_toggle_theme: Callable[[], None], expanded: bool = True,
                 on_toggle: Callable[[bool], None] | None = None):
        super().__init__(parent, fg_color=colors["sidebar"], corner_radius=0, border_width=0)
        self._c = colors
        self._on_navigate, self._on_toggle_theme, self._on_toggle = on_navigate, on_toggle_theme, on_toggle
        self.expanded = expanded
        self._active = "dashboard"
        self._buttons: Dict[str, ctk.CTkButton] = {}
        self.grid_propagate(False)
        self.configure(width=EXPANDED_W if expanded else COLLAPSED_W)

        # brand
        brand = ctk.CTkFrame(self, fg_color="transparent")
        brand.pack(fill="x", padx=18, pady=(26, 22))
        logo = logo_image(80, colors["accent"])
        ctk.CTkLabel(brand, text="", image=ctk.CTkImage(light_image=logo, dark_image=logo, size=(42, 42))).pack(side="left")
        self._brand_text = ctk.CTkFrame(brand, fg_color="transparent")
        ctk.CTkLabel(self._brand_text, text=S.APP_NAME, font=font(21, "bold"), text_color=colors["text"],
                     anchor="w").pack(anchor="w")
        ctk.CTkLabel(self._brand_text, text=S.APP_TAGLINE, font=font(12), text_color=colors["text_muted"],
                     anchor="w").pack(anchor="w", pady=(0, 0))
        if expanded:
            self._brand_text.pack(side="left", padx=(12, 0))

        self._nav = ctk.CTkFrame(self, fg_color="transparent")
        self._nav.pack(fill="x", padx=14)
        for key, label, icon in NAV_ITEMS:
            b = ctk.CTkButton(
                self._nav, text="", height=48, corner_radius=14, anchor="w", font=font(14, "bold"),
                fg_color="transparent", hover_color=colors["accent_soft"], text_color=colors["text_muted"],
                compound="left", command=lambda k=key: self._on_navigate(k))
            b.pack(fill="x", pady=3)
            self._buttons[key] = b

        # bottom area
        self._bottom = ctk.CTkFrame(self, fg_color="transparent")
        self._bottom.pack(side="bottom", fill="x", padx=14, pady=(0, 18))
        self._version = ctk.CTkLabel(self._bottom, text=f"v{S.APP_VERSION}", font=font(11), text_color=colors["text_muted"])
        self._version.pack(side="bottom", pady=(10, 0))
        self._theme_btn = ctk.CTkButton(
            self._bottom, text="", height=44, corner_radius=14, anchor="w", font=font(13, "bold"),
            fg_color=colors["surface_alt"], hover_color=colors["accent_soft"], text_color=colors["text"],
            compound="left", command=self._on_toggle_theme)
        self._theme_btn.pack(fill="x", pady=(0, 6))
        self._collapse_btn = ctk.CTkButton(
            self._bottom, text="", height=44, corner_radius=14, anchor="w", font=font(13, "bold"),
            fg_color="transparent", hover_color=colors["accent_soft"], text_color=colors["text_muted"],
            compound="left", command=self.toggle)
        self._collapse_btn.pack(fill="x")
        self._refresh_labels()
        self.set_active("dashboard")

    # ------------------------------------------------------------------
    def _refresh_labels(self) -> None:
        c = self._c
        for key, label, icon in NAV_ITEMS:
            active = key == self._active
            col = c["accent"] if active else c["glyph"]
            self._buttons[key].configure(
                text=f"   {label}" if self.expanded else "", image=glyph(icon, 22, col),
                fg_color=c["accent_soft"] if active else "transparent",
                text_color=c["accent"] if active else c["text_muted"])
        dark = c["mode"] == "dark"
        self._theme_btn.configure(
            text=("   Light mode" if dark else "   Dark mode") if self.expanded else "",
            image=glyph("sun" if dark else "moon", 20, c["glyph"]))
        self._collapse_btn.configure(text="   Collapse" if self.expanded else "", image=glyph("menu", 20, c["glyph"]))
        self._version.configure(text=f"v{S.APP_VERSION}" if self.expanded else "")

    def set_active(self, key: str) -> None:
        self._active = key
        self._refresh_labels()

    def toggle(self) -> None:
        self.expanded = not self.expanded
        self.configure(width=EXPANDED_W if self.expanded else COLLAPSED_W)
        if self.expanded:
            self._brand_text.pack(side="left", padx=(12, 0))
        else:
            self._brand_text.pack_forget()
        self._refresh_labels()
        if self._on_toggle:
            self._on_toggle(self.expanded)
