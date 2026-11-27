"""Settings screen."""
from __future__ import annotations

from tkinter import messagebox

import customtkinter as ctk

from components.glyphs import glyph
from components.ui import Card, font, segmented
from config import settings as S
from database import database
from services import weather_service
from utils.validators import validate_city_name
from views.base import BaseView

REFRESH_CHOICES = {"Off": 0, "Every 5 minutes": 5, "Every 10 minutes": 10, "Every 30 minutes": 30}
THEME_CHOICES = {"Light": "light", "Dark": "dark", "System": "system"}
SHORTCUTS = (("Ctrl + F", "Focus the search box"), ("Ctrl + D", "Add / remove favorite"), ("F5  /  Ctrl + R", "Refresh weather"),
             ("Ctrl + 1 … 5", "Switch screen"), ("Ctrl + T", "Toggle dark mode"), ("Ctrl + Q", "Quit"))


class SettingsView(BaseView):
    def __init__(self, parent, app, colors):
        super().__init__(parent, app, colors)
        c = colors
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=32, pady=(30, 14))
        ctk.CTkLabel(head, text="Settings", font=font(28, "bold"), text_color=c["text"]).pack(anchor="w")
        ctk.CTkLabel(head, text="Customize your SkyView experience", font=font(14), text_color=c["text_muted"]).pack(anchor="w")

        self.scroll = ctk.CTkScrollableFrame(self, fg_color="transparent", corner_radius=0,
                                             scrollbar_button_color=c["border"], scrollbar_button_hover_color=c["text_muted"])
        self.scroll.grid(row=1, column=0, sticky="nsew", padx=(20, 14))
        s = app.settings

        self._theme = self._seg_row(self._section("Appearance", "palette"), "Theme", list(THEME_CHOICES),
                                    next((k for k, v in THEME_CHOICES.items() if v == s["theme"]), "System"))
        sec = self._section("Units", "thermo")
        self._temp = self._seg_row(sec, "Temperature", ["Celsius", "Fahrenheit"], s["temperature_unit"])
        self._wind = self._seg_row(sec, "Wind speed", ["km/h", "mph", "m/s"], s["wind_unit"])
        self._press = self._seg_row(sec, "Pressure", ["hPa", "inHg", "mmHg"], s["pressure_unit"])
        ctk.CTkLabel(sec, text="Choosing mph also switches visibility and rainfall to miles / inches.", font=font(12),
                     text_color=c["text_muted"]).pack(anchor="w", padx=24, pady=(0, 18))

        sec = self._section("Startup & updates", "refresh")
        row = ctk.CTkFrame(sec, fg_color="transparent")
        row.pack(fill="x", padx=24, pady=(0, 6))
        ctk.CTkLabel(row, text="Default city", width=130, anchor="w", font=font(14, "bold"), text_color=c["text"]).pack(side="left")
        self._city = ctk.CTkEntry(row, width=300, height=40, corner_radius=12, border_width=1, border_color=c["border"],
                                  fg_color=c["surface_alt"], text_color=c["text"], placeholder_text="e.g. Chennai",
                                  placeholder_text_color=c["text_muted"], font=font(14))
        self._city.pack(side="left")
        if s["default_city"]:
            self._city.insert(0, s["default_city"])
        ctk.CTkLabel(sec, text="Loaded automatically when SkyView starts. Leave empty to start on the welcome screen.",
                     font=font(12), text_color=c["text_muted"]).pack(anchor="w", padx=24, pady=(0, 14))
        row = ctk.CTkFrame(sec, fg_color="transparent")
        row.pack(fill="x", padx=24, pady=(0, 20))
        ctk.CTkLabel(row, text="Auto-refresh", width=130, anchor="w", font=font(14, "bold"), text_color=c["text"]).pack(side="left")
        cur = next((k for k, v in REFRESH_CHOICES.items() if v == int(s["auto_refresh_minutes"])), "Every 10 minutes")
        self._refresh = ctk.CTkOptionMenu(
            row, values=list(REFRESH_CHOICES), width=200, height=38, corner_radius=12, fg_color=c["surface_alt"],
            button_color=c["border"], button_hover_color=c["text_muted"], text_color=c["text"],
            dropdown_fg_color=c["surface"], dropdown_text_color=c["text"], dropdown_hover_color=c["accent_soft"],
            font=font(14, "bold"), dropdown_font=font(14))
        self._refresh.set(cur)
        self._refresh.pack(side="left")

        sec = self._section("Your data", "download")
        row = ctk.CTkFrame(sec, fg_color="transparent")
        row.pack(fill="x", padx=24, pady=(0, 22))
        for text, cmd in (("Clear search history", self._clear_search), ("Clear weather history", self._clear_wh),
                          ("Clear cached forecasts", self._clear_cache)):
            ctk.CTkButton(row, text=text, height=40, corner_radius=12, font=font(13, "bold"), fg_color=c["surface_alt"],
                          hover_color=c["border"], text_color=c["text"], command=cmd).pack(side="left", padx=(0, 10))

        sec = self._section("Keyboard shortcuts", "bell")
        grid = ctk.CTkFrame(sec, fg_color="transparent")
        grid.pack(fill="x", padx=24, pady=(0, 20))
        for i, (keys, what) in enumerate(SHORTCUTS):
            cell = ctk.CTkFrame(grid, fg_color="transparent")
            cell.grid(row=i // 2, column=i % 2, sticky="w", padx=(0, 40), pady=4)
            ctk.CTkLabel(cell, text=keys, font=font(12, "bold"), text_color=c["accent"], fg_color=c["accent_soft"],
                         corner_radius=8, padx=10, pady=3).pack(side="left")
            ctk.CTkLabel(cell, text=what, font=font(13), text_color=c["text_muted"]).pack(side="left", padx=10)

        sec = self._section("About", "info")
        ctk.CTkLabel(sec, text=f"{S.APP_NAME} {S.APP_VERSION}  ·  Weather & geocoding data from Open-Meteo.com (no API key needed)\n"
                               "Built with Python, CustomTkinter, Matplotlib, Pillow and SQLite.",
                     font=font(13), text_color=c["text_muted"], justify="left", anchor="w").pack(anchor="w", padx=24, pady=(0, 22))

        ctk.CTkButton(self.scroll, text="  Save changes", image=glyph("check", 18, c["on_accent"]), compound="left",
                      height=52, corner_radius=16, font=font(16, "bold"), fg_color=c["accent"], hover_color=c["accent_hover"],
                      text_color=c["on_accent"], command=self._save).pack(fill="x", padx=12, pady=(8, 30))

    # ------------------------------------------------------------------ builders
    def _section(self, title: str, icon: str) -> Card:
        c = self.c
        card = Card(self.scroll, c, radius=20)
        card.pack(fill="x", padx=12, pady=7)
        head = ctk.CTkFrame(card, fg_color="transparent")
        head.pack(fill="x", padx=22, pady=(18, 14))
        ctk.CTkLabel(head, text="", image=glyph(icon, 20, c["accent"])).pack(side="left")
        ctk.CTkLabel(head, text=title, font=font(17, "bold"), text_color=c["text"]).pack(side="left", padx=10)
        return card

    def _seg_row(self, card: Card, label: str, values, current: str) -> ctk.CTkSegmentedButton:
        c = self.c
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=24, pady=(0, 14))
        ctk.CTkLabel(row, text=label, width=130, anchor="w", font=font(14, "bold"), text_color=c["text"]).pack(side="left")
        seg = segmented(row, c, values)
        seg.set(current if current in values else values[0])
        seg.pack(side="left")
        return seg

    # ------------------------------------------------------------------ actions
    def _save(self) -> None:
        city = self._city.get().strip()
        if city:
            ok, msg = validate_city_name(city)
            if not ok:
                self.app.toast.show(msg, "warning")
                return
        new = {
            "theme": THEME_CHOICES[self._theme.get()],
            "temperature_unit": self._temp.get(),
            "wind_unit": self._wind.get(),
            "pressure_unit": self._press.get(),
            "default_city": city,
            "auto_refresh_minutes": REFRESH_CHOICES[self._refresh.get()],
        }
        self.app.apply_settings(new)

    def _clear_search(self) -> None:
        if messagebox.askyesno("Clear", "Delete all search history?", parent=self.winfo_toplevel()):
            database.clear_search_history()
            self.app.toast.show("Search history cleared", "success")

    def _clear_wh(self) -> None:
        if messagebox.askyesno("Clear", "Delete all stored weather snapshots?", parent=self.winfo_toplevel()):
            database.clear_weather_history()
            self.app.toast.show("Weather history cleared", "success")

    def _clear_cache(self) -> None:
        database.clear_cache()
        weather_service.clear_memory_cache()
        self.app.toast.show("Cached forecasts cleared", "success")
