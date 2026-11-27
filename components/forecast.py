"""Hourly strip and 7-day forecast list."""
from __future__ import annotations

import tkinter as tk
from typing import List

import customtkinter as ctk

from components.ui import Card, font, sc
from components.weather_icons import ctk_icon
from models.weather import DailyForecast, HourlyForecast
from utils.colors import blend, hex_to_rgb, rgb_to_hex
from utils.units import Units
from utils.weather_codes import get_description, icon_kind


def temp_color(c: float) -> str:
    """Map a Celsius temperature to a blue -> green -> amber -> red colour."""
    stops = [(-10, "#6C8CFF"), (5, "#3FA7FF"), (15, "#2CC9A5"), (24, "#F2C94C"), (32, "#FF8A3D"), (40, "#F0463A")]
    if c <= stops[0][0]:
        return stops[0][1]
    for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
        if c <= t1:
            f = (c - t0) / (t1 - t0)
            a, b = hex_to_rgb(c0), hex_to_rgb(c1)
            return rgb_to_hex([a[i] + (b[i] - a[i]) * f for i in range(3)])
    return stops[-1][1]


class HourlyStrip(ctk.CTkScrollableFrame):
    def __init__(self, parent, colors: dict):
        super().__init__(parent, orientation="horizontal", fg_color="transparent", height=186, corner_radius=0,
                         scrollbar_button_color=colors["border"], scrollbar_button_hover_color=colors["text_muted"])
        self._c = colors

    def set_hours(self, hours: List[HourlyForecast], units: Units) -> None:
        for child in self.winfo_children():
            child.destroy()
        c = self._c
        for i, h in enumerate(hours):
            first = i == 0
            card = ctk.CTkFrame(self, width=82, height=160, corner_radius=18,
                                fg_color=c["accent"] if first else c["surface"],
                                border_width=0 if first else 1, border_color=c["border"])
            card.pack(side="left", padx=(0, 10), pady=(2, 4))
            card.pack_propagate(False)
            fg = "#FFFFFF" if first else c["text"]
            muted = "#DCE7FF" if first else c["text_muted"]
            label = "Now" if first else (h.time.strftime("%I %p").lstrip("0"))
            ctk.CTkLabel(card, text=label, font=font(13, "bold" if first else "normal"), text_color=muted).pack(pady=(14, 2))
            kind = icon_kind(h.weather_code, h.is_day)
            img = ctk_icon(kind, 44, c if not first else {"cloud": "#FFFFFF", "cloud_shade": "#CFE0F7"})
            ctk.CTkLabel(card, text="", image=img).pack(pady=2)
            ctk.CTkLabel(card, text=units.temp_short(h.temperature), font=font(17, "bold"), text_color=fg).pack()
            pop = h.precipitation_probability
            ctk.CTkLabel(card, text=f"{pop:.0f}%" if pop >= 10 else " ", font=font(12, "bold"),
                         text_color="#BFD6FF" if first else "#3B82F6").pack(pady=(2, 0))


class DailyList(Card):
    def __init__(self, parent, colors: dict):
        super().__init__(parent, colors)
        self._c = colors

    def set_days(self, days: List[DailyForecast], units: Units) -> None:
        for child in self.winfo_children():
            child.destroy()
        c = self._c
        lo = min(d.temp_min for d in days)
        hi = max(d.temp_max for d in days)
        span = (hi - lo) or 1.0
        self.columnconfigure(0, weight=1)
        for i, d in enumerate(days):
            row = ctk.CTkFrame(self, fg_color="transparent")
            row.grid(row=i * 2, column=0, sticky="ew", padx=22, pady=(14 if i == 0 else 0, 14 if i == len(days) - 1 else 0))
            row.columnconfigure(4, weight=1)
            name = "Today" if i == 0 else d.date.strftime("%A")
            ctk.CTkLabel(row, text=name, width=108, anchor="w", font=font(15, "bold"), text_color=c["text"]).grid(row=0, column=0, pady=10)
            ctk.CTkLabel(row, text="", image=ctk_icon(icon_kind(d.weather_code, True), 36, c)).grid(row=0, column=1, padx=(0, 8))
            ctk.CTkLabel(row, text=get_description(d.weather_code), width=150, anchor="w", font=font(13),
                         text_color=c["text_muted"]).grid(row=0, column=2)
            pop = d.precipitation_probability
            ctk.CTkLabel(row, text=f"{pop:.0f}%" if pop >= 10 else "", width=48, anchor="e", font=font(13, "bold"),
                         text_color="#3B82F6").grid(row=0, column=3, padx=(0, 14))
            bar = _RangeBar(row, c, (d.temp_min - lo) / span, (d.temp_max - lo) / span, d.temp_min, d.temp_max)
            bar.grid(row=0, column=4, sticky="ew", padx=(0, 12))
            ctk.CTkLabel(row, text=units.temp_short(d.temp_min), width=44, anchor="e", font=font(14),
                         text_color=c["text_muted"]).grid(row=0, column=5)
            ctk.CTkLabel(row, text=units.temp_short(d.temp_max), width=44, anchor="e", font=font(15, "bold"),
                         text_color=c["text"]).grid(row=0, column=6)
            if i < len(days) - 1:
                ctk.CTkFrame(self, height=1, fg_color=c["border"]).grid(row=i * 2 + 1, column=0, sticky="ew", padx=22)


class _RangeBar(tk.Canvas):
    """Temperature range pill on a track (week-relative), coloured by temperature."""

    def __init__(self, parent, colors: dict, f0: float, f1: float, t0: float, t1: float):
        super().__init__(parent, height=sc(10), bg=colors["surface"], highlightthickness=0, bd=0)
        self._c, self._f0, self._f1, self._t0, self._t1 = colors, f0, f1, t0, t1
        self.bind("<Configure>", lambda e: self._draw())

    def _draw(self) -> None:
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 20:
            return
        r = h / 2
        self.create_line(r, h / 2, w - r, h / 2, fill=self._c["surface_alt"], width=h, capstyle="round")
        x0 = r + (w - 2 * r) * self._f0
        x1 = max(x0 + h, r + (w - 2 * r) * self._f1)
        steps = max(2, int((x1 - x0) / 4))
        for i in range(steps):
            t = i / (steps - 1)
            col = temp_color(self._t0 + (self._t1 - self._t0) * t)
            xa = x0 + (x1 - x0) * i / steps
            xb = x0 + (x1 - x0) * (i + 1) / steps + 1
            self.create_line(xa, h / 2, xb, h / 2, fill=col, width=h)
        self.create_oval(x0 - r, 0, x0 + r, h, fill=temp_color(self._t0), outline="")
        self.create_oval(x1 - r, 0, x1 + r, h, fill=temp_color(self._t1), outline="")
