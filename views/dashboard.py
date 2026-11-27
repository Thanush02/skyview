"""Main weather dashboard."""
from __future__ import annotations

import tkinter as tk
from typing import Optional

import customtkinter as ctk

from components.charts import LineChart
from components.forecast import DailyList, HourlyStrip
from components.glyphs import glyph
from components.hero import Hero
from components.metric_cards import AirCard, MetricCard, SunCard, UVCard, WindCard
from components.search_bar import SearchBar
from components.ui import Card, IconButton, font, section_title, segmented
from components.weather_icons import ctk_icon
from config import settings as S
from database import database
from models.weather import WeatherData
from services import weather_service
from utils.insights import build_insights
from utils.timefmt import clock
from utils.units import Units, compass_point
from views.base import BaseView

POPULAR = ("London", "Tokyo", "New York", "Dubai", "Sydney", "Paris")
LEVEL_COLORS = {"danger": "danger", "warning": "warning", "info": "accent", "good": "success"}


class DashboardView(BaseView):
    def __init__(self, parent, app, colors):
        super().__init__(parent, app, colors)
        c = colors
        self._data: Optional[WeatherData] = None
        self._units = Units()
        self._state = ""
        self._chart_tab = "Temperature"
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)

        # ---- top bar
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=32, pady=(26, 12))
        top.columnconfigure(0, weight=1)
        self.search = SearchBar(top, c, app.runner, weather_service.search_locations,
                                on_submit=app.search_city, on_select=app.search_city, on_locate=app.locate_me)
        self.search.grid(row=0, column=0, sticky="ew")
        self.btn_fav = IconButton(top, c, "star", app.toggle_favorite, box=54, size=22, tooltip="Add to favorites  (Ctrl+D)")
        self.btn_fav.grid(row=0, column=1, padx=(12, 0))
        self.btn_refresh = IconButton(top, c, "refresh", app.refresh, box=54, size=22, tooltip="Refresh  (F5)")
        self.btn_refresh.grid(row=0, column=2, padx=(8, 0))
        self.btn_export = IconButton(top, c, "download", app.export_forecast, box=54, size=22, tooltip="Export forecast to CSV")
        self.btn_export.grid(row=0, column=3, padx=(8, 0))

        # ---- body
        self.scroll = ctk.CTkScrollableFrame(self, fg_color="transparent", corner_radius=0,
                                             scrollbar_button_color=c["border"],
                                             scrollbar_button_hover_color=c["text_muted"])
        self.scroll.grid(row=1, column=0, sticky="nsew", padx=(20, 14), pady=(0, 6))
        self._welcome = self._build_welcome()
        self._loading = self._build_loading()
        self._error = self._build_error()
        self._content = self._build_content()
        self.show_welcome()
        self._clock_job = self.after(30000, self._tick_clock)

    # ================================================================== states
    def _show(self, name: str) -> None:
        for key, frame in (("welcome", self._welcome), ("loading", self._loading),
                           ("error", self._error), ("content", self._content)):
            if key == name:
                frame.pack(fill="x", padx=12, pady=(4, 24))
            else:
                frame.pack_forget()
        if name == "loading":
            self._progress.start()
        else:
            self._progress.stop()
        self._state = name
        self.after(40, lambda: self.scroll._parent_canvas.yview_moveto(0))
        has = name == "content"
        for b in (self.btn_fav, self.btn_export):
            b.configure(state="normal" if has else "disabled")
        self.btn_refresh.configure(state="normal" if (has or self._data) else "disabled")

    def show_welcome(self) -> None:
        self._rebuild_chips()
        self._show("welcome")

    def show_loading(self) -> None:
        self._show("loading")

    def show_error(self, message: str) -> None:
        self._error_msg.configure(text=message)
        self.search.set_busy(False)
        self._show("error")

    def _build_welcome(self) -> Card:
        c = self.c
        card = Card(self.scroll, c, radius=26)
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(pady=54, padx=30)
        ctk.CTkLabel(inner, text="", image=ctk_icon("partly_day", 150, c)).pack()
        ctk.CTkLabel(inner, text=f"Welcome to {S.APP_NAME}", font=font(34, "bold"), text_color=c["text"]).pack(pady=(8, 4))
        ctk.CTkLabel(inner, text="Search a city to see live conditions, hourly and 7-day forecasts, air quality and more.",
                     font=font(15), text_color=c["text_muted"], wraplength=520).pack()
        self._chips = ctk.CTkFrame(inner, fg_color="transparent")
        self._chips.pack(pady=(26, 0))
        row = ctk.CTkFrame(inner, fg_color="transparent")
        row.pack(pady=(22, 0))
        ctk.CTkButton(row, text="  Use my location", image=glyph("locate", 18, c["on_accent"]), compound="left",
                      height=46, corner_radius=14, font=font(14, "bold"), fg_color=c["accent"],
                      hover_color=c["accent_hover"], text_color=c["on_accent"], command=self.app.locate_me).pack(side="left", padx=6)
        ctk.CTkButton(row, text="  Search a city", image=glyph("search", 18, c["accent"]), compound="left", height=46,
                      corner_radius=14, font=font(14, "bold"), fg_color=c["accent_soft"], hover_color=c["border"],
                      text_color=c["accent"], command=self.search.focus).pack(side="left", padx=6)
        return card

    def _rebuild_chips(self) -> None:
        for w in self._chips.winfo_children():
            w.destroy()
        c = self.c
        recent, seen = [], set()
        for r in database.get_search_history(30):
            if r["city_name"] not in seen:
                seen.add(r["city_name"])
                recent.append(r["city_name"])
            if len(recent) >= 4:
                break
        names = recent + [p for p in POPULAR if p not in seen][: max(0, 6 - len(recent))]
        for name in names:
            ctk.CTkButton(self._chips, text=name, height=34, corner_radius=17, font=font(13, "bold"),
                          fg_color=c["surface_alt"], hover_color=c["accent_soft"], text_color=c["text"],
                          width=0, command=lambda n=name: self.app.search_city(n)).pack(side="left", padx=4)

    def _build_loading(self) -> Card:
        c = self.c
        card = Card(self.scroll, c, radius=26)
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(pady=90)
        ctk.CTkLabel(inner, text="", image=ctk_icon("cloud", 96, c)).pack()
        ctk.CTkLabel(inner, text="Fetching the latest weather…", font=font(18, "bold"), text_color=c["text"]).pack(pady=(8, 12))
        self._progress = ctk.CTkProgressBar(inner, mode="indeterminate", width=260, height=6, progress_color=c["accent"],
                                            fg_color=c["surface_alt"])
        self._progress.pack()
        return card

    def _build_error(self) -> Card:
        c = self.c
        card = Card(self.scroll, c, radius=26)
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(pady=70, padx=30)
        tile = ctk.CTkFrame(inner, width=72, height=72, corner_radius=24, fg_color=c["surface_alt"])
        tile.pack()
        tile.pack_propagate(False)
        ctk.CTkLabel(tile, text="", image=glyph("warn", 34, c["danger"])).place(relx=0.5, rely=0.5, anchor="center")
        ctk.CTkLabel(inner, text="Couldn't load the weather", font=font(22, "bold"), text_color=c["text"]).pack(pady=(16, 6))
        self._error_msg = ctk.CTkLabel(inner, text="", font=font(14), text_color=c["text_muted"], wraplength=480)
        self._error_msg.pack()
        row = ctk.CTkFrame(inner, fg_color="transparent")
        row.pack(pady=(22, 0))
        ctk.CTkButton(row, text="Try again", height=42, width=130, corner_radius=12, font=font(14, "bold"),
                      fg_color=c["accent"], hover_color=c["accent_hover"], text_color=c["on_accent"],
                      command=self.app.retry).pack(side="left", padx=6)
        ctk.CTkButton(row, text="Back to start", height=42, width=130, corner_radius=12, font=font(14, "bold"),
                      fg_color=c["surface_alt"], hover_color=c["border"], text_color=c["text"],
                      command=self.show_welcome).pack(side="left", padx=6)
        return card

    # ================================================================== content
    def _build_content(self) -> ctk.CTkFrame:
        c = self.c
        f = ctk.CTkFrame(self.scroll, fg_color="transparent")
        f.columnconfigure(0, weight=1)
        r = 1   # row 0 is reserved for the offline banner

        self._banner = ctk.CTkFrame(f, fg_color=c["surface"], corner_radius=14, border_width=1, border_color=c["warning"])
        self._banner_lbl = ctk.CTkLabel(self._banner, text="", font=font(13, "bold"), text_color=c["text"],
                                        image=glyph("warn", 18, c["warning"]), compound="left", padx=8)
        self._banner_lbl.pack(padx=16, pady=10, anchor="w")
        self._banner.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        self._banner.grid_remove()

        self.hero = Hero(f, c)
        self.hero.grid(row=r, column=0, sticky="ew", pady=(0, 6))
        r += 1

        self._insights_title = section_title(f, c, "Smart insights", "what matters in the next 24 hours")
        self._insights_title.grid(row=r, column=0, sticky="w", pady=(22, 10)); r += 1
        self._insights = ctk.CTkFrame(f, fg_color="transparent")
        self._insights.grid(row=r, column=0, sticky="ew"); r += 1

        section_title(f, c, "Conditions", "right now").grid(row=r, column=0, sticky="w", pady=(26, 10)); r += 1
        big = ctk.CTkFrame(f, fg_color="transparent")
        big.grid(row=r, column=0, sticky="ew"); r += 1
        big.columnconfigure((0, 1, 2), weight=1, uniform="big")
        self.wind = WindCard(big, c); self.wind.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        self.sun = SunCard(big, c); self.sun.grid(row=0, column=1, sticky="nsew", padx=7)
        self.air = AirCard(big, c); self.air.grid(row=0, column=2, sticky="nsew", padx=(7, 0))

        grid = ctk.CTkFrame(f, fg_color="transparent")
        grid.grid(row=r, column=0, sticky="ew", pady=(14, 0)); r += 1
        grid.columnconfigure((0, 1, 2, 3), weight=1, uniform="m")
        H = S.HUES
        self.m_feels = MetricCard(grid, c, "Feels like", "thermo", H["feels"])
        self.m_hum = MetricCard(grid, c, "Humidity", "drop", H["humidity"])
        self.m_press = MetricCard(grid, c, "Pressure", "gauge", H["pressure"])
        self.m_vis = MetricCard(grid, c, "Visibility", "eye", H["visibility"])
        self.m_uv = UVCard(grid, c)
        self.m_cloud = MetricCard(grid, c, "Cloud cover", "cloud", H["clouds"])
        self.m_rain = MetricCard(grid, c, "Precipitation", "umbrella", H["precip"])
        self.m_dew = MetricCard(grid, c, "Dew point", "drop", H["dew"])
        for i, card in enumerate((self.m_feels, self.m_hum, self.m_press, self.m_vis,
                                  self.m_uv, self.m_cloud, self.m_rain, self.m_dew)):
            card.grid(row=i // 4, column=i % 4, sticky="nsew", padx=(0 if i % 4 == 0 else 7, 0 if i % 4 == 3 else 7),
                      pady=(0 if i < 4 else 14, 0))

        section_title(f, c, "Hourly forecast", "next 24 hours").grid(row=r, column=0, sticky="w", pady=(30, 8)); r += 1
        self.hourly = HourlyStrip(f, c)
        self.hourly.grid(row=r, column=0, sticky="ew"); r += 1

        head = ctk.CTkFrame(f, fg_color="transparent")
        head.grid(row=r, column=0, sticky="ew", pady=(24, 10)); r += 1
        section_title(head, c, "Trends", "hover the chart for exact values").pack(side="left")
        self.tabs = segmented(head, c, ["Temperature", "Rain chance", "Wind", "Humidity"], self._set_chart, height=36)
        self.tabs.set(self._chart_tab)
        self.tabs.pack(side="right")
        chart_card = Card(f, c)
        chart_card.grid(row=r, column=0, sticky="ew"); r += 1
        self.chart = LineChart(chart_card, c, height=270)
        self.chart.pack(fill="x", padx=14, pady=14)

        section_title(f, c, "7-day forecast").grid(row=r, column=0, sticky="w", pady=(28, 10)); r += 1
        self.daily = DailyList(f, c)
        self.daily.grid(row=r, column=0, sticky="ew"); r += 1

        self._footer = ctk.CTkLabel(f, text="", font=font(12), text_color=c["text_muted"])
        self._footer.grid(row=r, column=0, pady=(26, 4))
        return f

    # ================================================================== data
    def display(self, data: WeatherData, units: Units) -> None:
        self._data, self._units = data, units
        self.search.set_busy(False)
        self.search.set_text(data.location.short_label)
        self._show("content")
        c = self.c

        if data.offline:
            self._banner_lbl.configure(text=f"You're offline — showing data saved at {clock(data.fetched_local)}. "
                                            f"Reconnect and press refresh for live data.")
            self._banner.grid()
        else:
            self._banner.grid_remove()
        self.hero.set_weather(data, units)
        self._fill_insights(data, units)

        cur, u = data.current, units
        self.wind.set_wind(cur.wind_speed, cur.wind_gusts, cur.wind_direction, u)
        self.sun.set_sun(data)
        self.air.set_air(data.air_quality)
        self.m_feels.set(u.temp(cur.feels_like), "Warmer than actual" if cur.feels_like > cur.temperature + 1
                         else "Cooler than actual" if cur.feels_like < cur.temperature - 1 else "Similar to actual")
        hum = cur.humidity
        self.m_hum.set(f"{hum:.0f}%", "Dry" if hum < 35 else "Comfortable" if hum < 60 else "Humid" if hum < 80 else "Very humid")
        self.m_press.set(u.pressure_text(cur.pressure), "Low" if cur.pressure < 1009 else "Normal" if cur.pressure < 1023 else "High")
        vis = cur.visibility_km
        self.m_vis.set(u.distance_text(vis), "Excellent" if vis >= 10 else "Good" if vis >= 5 else "Moderate" if vis >= 2 else "Poor")
        self.m_uv.set_uv(cur.uv_index)
        cc = cur.cloud_cover
        self.m_cloud.set(f"{cc:.0f}%", "Clear" if cc < 20 else "Partly cloudy" if cc < 60 else "Mostly cloudy" if cc < 90 else "Overcast")
        self.m_rain.set(u.precip_text(cur.precipitation), "Last hour")
        self.m_dew.set(u.temp(cur.dew_point), "Muggy" if cur.dew_point >= 21 else "Comfortable" if cur.dew_point >= 10 else "Dry")

        self.hourly.set_hours(data.next_hours(24), u)
        self.daily.set_days(data.daily, u)
        self._set_chart(self._chart_tab)
        self._footer.configure(text=f"Weather data by Open-Meteo.com  ·  updated {clock(data.fetched_local)} (local time at {data.city})")
        self.update_favorite_button()
        self.after(50, lambda: self.scroll._parent_canvas.yview_moveto(0))

    def _fill_insights(self, data: WeatherData, units: Units) -> None:
        for w in self._insights.winfo_children():
            w.destroy()
        c = self.c
        items = build_insights(data, units)
        cols = 3
        for i in range(cols):
            self._insights.columnconfigure(i, weight=1, uniform="ins")
        for i, ins in enumerate(items):
            col = c[LEVEL_COLORS[ins.level]]
            card = Card(self._insights, c, radius=16)
            card.grid(row=i // cols, column=i % cols, sticky="nsew",
                      padx=(0 if i % cols == 0 else 6, 0 if i % cols == cols - 1 else 6), pady=(0 if i < cols else 12, 0))
            bar = ctk.CTkFrame(card, width=5, height=1, corner_radius=3, fg_color=col)
            bar.pack(side="left", fill="y", padx=(14, 0), pady=14)
            body = ctk.CTkFrame(card, fg_color="transparent")
            body.pack(side="left", fill="both", expand=True, padx=12, pady=12)
            ctk.CTkLabel(body, text=ins.title, font=font(15, "bold"), text_color=c["text"], anchor="w").pack(anchor="w")
            ctk.CTkLabel(body, text=ins.text, font=font(13), text_color=c["text_muted"], anchor="w", justify="left",
                         wraplength=250).pack(anchor="w", pady=(2, 0))

    def _set_chart(self, tab: str) -> None:
        self._chart_tab = tab
        self.tabs.set(tab)
        if not self._data:
            return
        u, c = self._units, self.c
        hours = self._data.next_hours(24)
        xs = [h.time for h in hours]
        if tab == "Temperature":
            ys = [u.temp_value(h.temperature) for h in hours]
            self.chart.plot(xs, ys, color=c["accent"], fmt=lambda v: f"{v:.0f}{u.temp_symbol}", y_fmt=lambda v: f"{v:.0f}°")
        elif tab == "Rain chance":
            self.chart.plot(xs, [h.precipitation_probability for h in hours], kind="bar", color="#3B82F6",
                            fmt=lambda v: f"{v:.0f}%", y_max=100, y_min=0)
        elif tab == "Wind":
            self.chart.plot(xs, [u.wind_value(h.wind_speed) for h in hours], color=S.HUES["wind"],
                            fmt=lambda v: f"{v:.0f} {u.wind}", y_fmt=lambda v: f"{v:.0f}")
        else:
            self.chart.plot(xs, [h.humidity for h in hours], color=S.HUES["humidity"], fmt=lambda v: f"{v:.0f}%")

    def update_favorite_button(self) -> None:
        if not self._data:
            return
        fav = database.is_favorite(round(self._data.latitude, 4), round(self._data.longitude, 4))
        self.btn_fav.set_glyph("star_fill" if fav else "star", self.c["warning"] if fav else self.c["glyph"])

    def _tick_clock(self) -> None:
        try:
            if self._state == "content" and self.winfo_ismapped():
                self.hero.refresh_clock()
            self._clock_job = self.after(30000, self._tick_clock)
        except tk.TclError:
            pass

    @property
    def current_data(self) -> Optional[WeatherData]:
        return self._data
