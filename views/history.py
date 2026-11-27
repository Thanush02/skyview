"""Search history and weather-snapshot history screens."""
from __future__ import annotations

from tkinter import filedialog, messagebox
from datetime import datetime

import customtkinter as ctk

from components.charts import LineChart
from components.glyphs import glyph
from components.ui import Card, IconButton, bind_click, font, segmented
from database import database
from models.weather import Location
from utils.export import export_history_csv
from utils.timefmt import time_ago
from views.base import BaseView


def _header(parent, c, title, subtitle):
    head = ctk.CTkFrame(parent, fg_color="transparent")
    titles = ctk.CTkFrame(head, fg_color="transparent")
    titles.pack(side="left")
    ctk.CTkLabel(titles, text=title, font=font(28, "bold"), text_color=c["text"]).pack(anchor="w")
    sub = ctk.CTkLabel(titles, text=subtitle, font=font(14), text_color=c["text_muted"])
    sub.pack(anchor="w")
    return head, sub


class SearchHistoryView(BaseView):
    def __init__(self, parent, app, colors):
        super().__init__(parent, app, colors)
        c = colors
        self.rowconfigure(2, weight=1)
        self.columnconfigure(0, weight=1)
        head, self._sub = _header(self, c, "Search history", "")
        head.grid(row=0, column=0, sticky="ew", padx=32, pady=(30, 14))
        IconButton(head, c, "trash", self._clear, box=48, tooltip="Clear search history", color=c["danger"]).pack(side="right")
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=1, column=0, sticky="ew", padx=32, pady=(0, 10))
        self._filter = ctk.CTkEntry(bar, placeholder_text="Filter searches…", height=44, corner_radius=14, border_width=1,
                                    border_color=c["border"], fg_color=c["surface"], text_color=c["text"],
                                    placeholder_text_color=c["text_muted"], font=font(14))
        self._filter.pack(fill="x")
        self._filter.bind("<KeyRelease>", lambda e: self._render(), add="+")
        self.scroll = ctk.CTkScrollableFrame(self, fg_color="transparent", corner_radius=0,
                                             scrollbar_button_color=c["border"], scrollbar_button_hover_color=c["text_muted"])
        self.scroll.grid(row=2, column=0, sticky="nsew", padx=(20, 14))
        self._rows: list = []

    def on_show(self) -> None:
        self._rows = database.get_search_history(200)
        self._render()

    def _render(self) -> None:
        for w in self.scroll.winfo_children():
            w.destroy()
        c = self.c
        q = self._filter.get().strip().lower()
        rows = [r for r in self._rows if q in f"{r['city_name']} {r['country']} {r.get('admin1', '')}".lower()]
        self._sub.configure(text=f"{len(self._rows)} recent searches" if self._rows else "Your searches will appear here")
        if not rows:
            ctk.CTkLabel(self.scroll, text="No searches found" if self._rows else "No searches yet — try looking up a city!",
                         font=font(15), text_color=c["text_muted"]).pack(pady=60)
            return
        card = Card(self.scroll, c, radius=20)
        card.pack(fill="x", padx=12, pady=6)
        for i, r in enumerate(rows):
            row = ctk.CTkFrame(card, fg_color="transparent", corner_radius=12)
            row.pack(fill="x", padx=10, pady=(10 if i == 0 else 0, 10 if i == len(rows) - 1 else 0))
            tile = ctk.CTkFrame(row, width=40, height=40, corner_radius=12, fg_color=c["accent_soft"])
            tile.pack(side="left", padx=(8, 14), pady=8)
            tile.pack_propagate(False)
            ctk.CTkLabel(tile, text="", image=glyph("pin", 18, c["accent"])).place(relx=0.5, rely=0.5, anchor="center")
            info = ctk.CTkFrame(row, fg_color="transparent")
            info.pack(side="left")
            ctk.CTkLabel(info, text=r["city_name"], font=font(15, "bold"), text_color=c["text"], anchor="w").pack(anchor="w")
            sub = ", ".join(p for p in (r.get("admin1"), r["country"]) if p and p != r["city_name"])
            ctk.CTkLabel(info, text=sub or " ", font=font(12), text_color=c["text_muted"], anchor="w").pack(anchor="w")
            ctk.CTkButton(row, text="", image=glyph("x", 14, c["text_muted"]), width=34, height=34, corner_radius=10,
                          fg_color="transparent", hover_color=c["surface_alt"],
                          command=lambda rid=r["id"]: self._delete(rid)).pack(side="right", padx=(0, 8))
            ctk.CTkLabel(row, text=time_ago(r["searched_at"]), font=font(12), text_color=c["text_muted"]).pack(side="right", padx=10)
            loc = Location(name=r["city_name"], country=r["country"], latitude=r["latitude"], longitude=r["longitude"],
                           admin1=r.get("admin1", ""))
            bind_click(row, lambda l=loc: self.app.search_city(l),
                       lambda row=row: row.configure(fg_color=c["surface_alt"]),
                       lambda row=row: row.configure(fg_color="transparent"))
            for w in row.winfo_children():
                if isinstance(w, ctk.CTkButton):
                    w.configure(cursor="arrow")
                    w.bind("<Button-1>", lambda e: "break")

    def _delete(self, rid: int) -> None:
        database.delete_search_entry(rid)
        self.on_show()

    def _clear(self) -> None:
        if self._rows and messagebox.askyesno("Clear history", "Delete all search history?", parent=self.winfo_toplevel()):
            database.clear_search_history()
            self.on_show()
            self.app.toast.show("Search history cleared", "info")


METRICS = ("Temperature", "Feels like", "Humidity", "Wind", "Pressure")


class WeatherHistoryView(BaseView):
    def __init__(self, parent, app, colors):
        super().__init__(parent, app, colors)
        c = colors
        self._metric = "Temperature"
        self._rows: list = []
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)
        head, self._sub = _header(self, c, "Weather history", "")
        head.grid(row=0, column=0, sticky="ew", padx=32, pady=(30, 14))
        IconButton(head, c, "trash", self._clear, box=48, tooltip="Clear weather history", color=c["danger"]).pack(side="right")
        IconButton(head, c, "download", self._export, box=48, tooltip="Export to CSV").pack(side="right", padx=8)

        self.scroll = ctk.CTkScrollableFrame(self, fg_color="transparent", corner_radius=0,
                                             scrollbar_button_color=c["border"], scrollbar_button_hover_color=c["text_muted"])
        self.scroll.grid(row=1, column=0, sticky="nsew", padx=(20, 14))

        ctl = ctk.CTkFrame(self.scroll, fg_color="transparent")
        ctl.pack(fill="x", padx=12, pady=(0, 10))
        self._city = ctk.StringVar(value="All cities")
        self._menu = ctk.CTkOptionMenu(
            ctl, values=["All cities"], variable=self._city, command=lambda _v: self._reload(), width=210, height=38,
            corner_radius=12, fg_color=c["surface"], button_color=c["surface_alt"], button_hover_color=c["border"],
            text_color=c["text"], dropdown_fg_color=c["surface"], dropdown_text_color=c["text"],
            dropdown_hover_color=c["accent_soft"], font=font(14, "bold"), dropdown_font=font(14))
        self._menu.pack(side="left")
        self._tabs = segmented(ctl, c, METRICS, self._set_metric)
        self._tabs.set(self._metric)
        self._tabs.pack(side="right")

        chart_card = Card(self.scroll, c)
        chart_card.pack(fill="x", padx=12, pady=(0, 14))
        self.chart = LineChart(chart_card, c, height=270)
        self.chart.pack(fill="x", padx=14, pady=14)

        self._table = Card(self.scroll, c)
        self._table.pack(fill="x", padx=12, pady=(0, 24))

    def on_show(self) -> None:
        cities = database.get_history_cities()
        self._menu.configure(values=["All cities"] + cities)
        if self._city.get() not in ["All cities"] + cities:
            self._city.set("All cities")
        self._reload()

    def _reload(self) -> None:
        city = None if self._city.get() == "All cities" else self._city.get()
        self._rows = database.get_weather_history(city, 400)
        n = len(self._rows)
        self._sub.configure(text=f"{n} snapshot{'s' if n != 1 else ''} recorded" if n else "Snapshots are saved every time you load a city")
        self._plot()
        self._fill_table()

    def _set_metric(self, m: str) -> None:
        self._metric = m
        self._plot()

    def _plot(self) -> None:
        u, c = self.app.units, self.c
        key, conv, fmt, color = {
            "Temperature": ("temperature", u.temp_value, lambda v: f"{v:.1f}{u.temp_symbol}", c["accent"]),
            "Feels like": ("feels_like", u.temp_value, lambda v: f"{v:.1f}{u.temp_symbol}", "#FF7A45"),
            "Humidity": ("humidity", lambda v: v, lambda v: f"{v:.0f}%", "#14B8A6"),
            "Wind": ("wind_speed", u.wind_value, lambda v: f"{v:.0f} {u.wind}", "#38BDF8"),
            "Pressure": ("pressure", u.pressure_value, lambda v: f"{v:.0f} {u.pressure}", "#F59E0B"),
        }[self._metric]
        xs, ys = [], []
        for r in self._rows:
            try:
                xs.append(datetime.fromisoformat(r["recorded_at"]))
                ys.append(conv(r[key]))
            except (TypeError, ValueError):
                continue
        self.chart.plot(xs, ys, color=color, fmt=fmt, y_fmt=lambda v: f"{v:.0f}", hour_ticks=None, x_format="%d %b, %I:%M %p",
                        empty_text="No snapshots yet — search for a city to start recording")

    def _fill_table(self) -> None:
        for w in self._table.winfo_children():
            w.destroy()
        c, u = self.c, self.app.units
        cols = ("Recorded", "City", "Temp", "Feels", "Humidity", "Wind", "Pressure", "Condition")
        grid = ctk.CTkFrame(self._table, fg_color="transparent")
        grid.pack(fill="x", padx=18, pady=14)
        for i in range(len(cols)):
            grid.columnconfigure(i, weight=3 if i in (0, 1, 7) else 2, uniform=f"c{i}")
        for i, h in enumerate(cols):
            ctk.CTkLabel(grid, text=h.upper(), font=font(11, "bold"), text_color=c["text_muted"], anchor="w").grid(
                row=0, column=i, sticky="w", padx=4, pady=(0, 8))
        rows = list(reversed(self._rows))[:40]
        if not rows:
            ctk.CTkLabel(grid, text="Nothing recorded yet", font=font(14), text_color=c["text_muted"]).grid(
                row=1, column=0, columnspan=len(cols), pady=24)
            return
        for r_i, r in enumerate(rows, start=1):
            try:
                stamp = datetime.fromisoformat(r["recorded_at"]).strftime("%d %b, %I:%M %p").lstrip("0")
            except ValueError:
                stamp = r["recorded_at"]
            vals = (stamp, r["city_name"], u.temp(r["temperature"]), u.temp(r["feels_like"]), f"{r['humidity']:.0f}%",
                    u.wind_text(r["wind_speed"]), u.pressure_text(r["pressure"]), r["weather_condition"])
            for i, v in enumerate(vals):
                ctk.CTkLabel(grid, text=v, font=font(13, "bold" if i in (1, 2) else "normal"),
                             text_color=c["text"] if i in (1, 2) else c["text_muted"], anchor="w").grid(
                    row=r_i, column=i, sticky="w", padx=4, pady=5)

    def _export(self) -> None:
        if not self._rows:
            self.app.toast.show("Nothing to export yet", "warning")
            return
        path = filedialog.asksaveasfilename(parent=self.winfo_toplevel(), defaultextension=".csv", initialfile="skyview_history.csv",
                                            filetypes=[("CSV file", "*.csv")])
        if path:
            try:
                export_history_csv(path, self._rows, self.app.units)
                self.app.toast.show("History exported", "success")
            except OSError as exc:
                self.app.toast.show(f"Export failed: {exc.strerror or exc}", "error")

    def _clear(self) -> None:
        if self._rows and messagebox.askyesno("Clear history", "Delete all stored weather snapshots?", parent=self.winfo_toplevel()):
            database.clear_weather_history()
            self.on_show()
            self.app.toast.show("Weather history cleared", "info")
