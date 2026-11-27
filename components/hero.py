"""Animated hero card: sky gradient, animated weather icon and falling rain / snow / stars."""
from __future__ import annotations

import math
import random
import tkinter as tk
from typing import List, Optional

from PIL import ImageTk

from components import ui
from components.graphics import gradient_image, round_corners, soft_glow
from components.ui import sc, tk_font
from components.weather_icons import render_icon
from config import settings as S
from models.weather import WeatherData
from utils.colors import blend
from utils.units import Units, compass_point
from utils.weather_codes import family, get_description, icon_kind, sky_theme

WHITE = "#FFFFFF"
FRAME_MS = 66


class Hero(tk.Canvas):
    HEIGHT = 300

    def __init__(self, parent, colors: dict):
        super().__init__(parent, height=sc(self.HEIGHT), bg=colors["bg"], highlightthickness=0, bd=0)
        self._c = colors
        self._data: Optional[WeatherData] = None
        self._units = Units()
        self._phase = 0.0
        self._icon_item = None
        self._icon_photo = None
        self._bg_photo = None
        self._particles: List[dict] = []
        self._kind = "cloud"
        self._fx = "none"
        self._tick_id = None
        self._resize_job = None
        self._last_size = (0, 0)
        self.bind("<Configure>", self._on_configure)
        self.bind("<Destroy>", self._on_destroy, add="+")

    # ------------------------------------------------------------------ public
    def set_weather(self, data: WeatherData, units: Units) -> None:
        self._data, self._units = data, units
        self._render()
        if self._tick_id is None:
            self._tick()

    def refresh_clock(self) -> None:
        """Called periodically so the displayed local time stays correct."""
        if self._data:
            self._render()

    # ------------------------------------------------------------------ rendering
    def _on_configure(self, event) -> None:
        if (event.width, event.height) == self._last_size:
            return
        self._last_size = (event.width, event.height)
        if self._resize_job:
            self.after_cancel(self._resize_job)
        self._resize_job = self.after(70, self._render)

    def _render(self) -> None:
        self._resize_job = None
        data = self._data
        w, h = self.winfo_width(), self.winfo_height()
        if not data or w < 120 or h < 80:
            return
        cur = data.current
        self.delete("all")
        theme = sky_theme(cur.weather_code, cur.is_day)
        c1, c2 = S.GRADIENTS[theme]
        img = gradient_image(w, h, c1, c2).convert("RGBA")
        img.alpha_composite(soft_glow(w, h, w * 0.78, h * 0.28, h * 0.62, (255, 255, 255), 55))
        self._bg_photo = ImageTk.PhotoImage(round_corners(img, sc(26), self._c["bg"]))
        self.create_image(0, 0, anchor="nw", image=self._bg_photo)

        self._kind = icon_kind(cur.weather_code, cur.is_day)
        self._setup_particles(w, h, c2, family(cur.weather_code), cur.is_day)

        pad = sc(38)
        u = self._units
        soft = "#E6F0FF" if theme not in ("snow", "fog", "cloud_day") else "#FFFFFF"
        loc = data.location
        self.create_text(pad, sc(34), anchor="nw", text=loc.name, font=tk_font(30, "bold"), fill=WHITE)
        sub = ", ".join(p for p in (loc.admin1, loc.country) if p and p != loc.name)
        now = data.local_now
        stamp = f"{now.strftime('%a, %d %b')}  ·  {now.strftime('%I:%M %p').lstrip('0')}"
        self.create_text(pad, sc(76), anchor="nw", text=f"{sub}   |   {stamp}" if sub else stamp,
                         font=tk_font(14), fill=soft)

        t = f"{u.temp_value(cur.temperature):.0f}"
        item = self.create_text(pad - sc(4), sc(104), anchor="nw", text=t, font=tk_font(92, "bold"), fill=WHITE)
        x1 = self.bbox(item)[2]
        self.create_text(x1 + sc(2), sc(122), anchor="nw", text=u.temp_symbol, font=tk_font(34, "bold"), fill=WHITE)
        self.create_text(pad, sc(224), anchor="nw", text=get_description(cur.weather_code),
                         font=tk_font(24, "bold"), fill=WHITE)
        today = data.today
        hi_lo = f"   ·   H {u.temp_short(today.temp_max)}  L {u.temp_short(today.temp_min)}" if today else ""
        self.create_text(pad, sc(260), anchor="nw",
                         text=f"Feels like {u.temp_short(cur.feels_like)}{hi_lo}", font=tk_font(14), fill=soft)

        # status chip (live / offline)
        label = "OFFLINE · cached" if data.offline else "LIVE"
        stamp = data.fetched_local.strftime("%I:%M %p").lstrip("0")
        chip_col = "#FFD166" if data.offline else "#7CF2B6"
        chip = self.create_text(w - pad, sc(33), anchor="ne", text=f"{label}  ·  {stamp}", font=tk_font(12, "bold"), fill=soft)
        bx0, by0, _bx1, by1 = self.bbox(chip)
        cy = (by0 + by1) // 2
        self.create_oval(bx0 - sc(18), cy - sc(5), bx0 - sc(8), cy + sc(5), fill=chip_col, outline="")

        icon_px = min(sc(230), h - sc(50))
        self._icon_px = icon_px
        ix, iy = w - sc(190) - max(0, (w - sc(900)) // 6), h // 2 + sc(14)
        self._icon_photo = ImageTk.PhotoImage(render_icon(self._kind, icon_px, self._phase, WHITE, "#D3DEEC", ss=3))
        self._icon_item = self.create_image(ix, iy, image=self._icon_photo)

    # ------------------------------------------------------------------ particles
    def _setup_particles(self, w: int, h: int, tint: str, fam: str, is_day: bool) -> None:
        self._particles = []
        rnd = random.Random(7)
        if fam in ("rain", "thunder"):
            self._fx, col = "rain", blend(tint, WHITE, 0.30)
            for _ in range(46):
                x, y, ln, sp = rnd.uniform(sc(24), w - sc(24)), rnd.uniform(sc(16), h - sc(16)), rnd.uniform(sc(12), sc(24)), rnd.uniform(sc(9), sc(16))
                item = self.create_line(x, y, x - ln * 0.28, y + ln, fill=col, width=max(1, sc(1.4)), capstyle="round")
                self._particles.append({"i": item, "x": x, "y": y, "ln": ln, "sp": sp})
        elif fam == "snow":
            self._fx = "snow"
            for _ in range(42):
                x, y, r, sp = rnd.uniform(sc(24), w - sc(24)), rnd.uniform(sc(16), h - sc(16)), rnd.uniform(sc(1.6), sc(3.6)), rnd.uniform(sc(1.2), sc(2.8))
                item = self.create_oval(x - r, y - r, x + r, y + r, fill="#F4F9FF", outline="")
                self._particles.append({"i": item, "x": x, "y": y, "r": r, "sp": sp, "ph": rnd.uniform(0, 6)})
        elif not is_day and fam in ("clear", "partly", "cloud"):
            self._fx = "stars"
            for _ in range(36):
                x, y, r = rnd.uniform(sc(24), w * 0.62), rnd.uniform(sc(16), h - sc(16)), rnd.uniform(sc(0.9), sc(2.2))
                item = self.create_oval(x - r, y - r, x + r, y + r, fill="#FFFFFF", outline="")
                self._particles.append({"i": item, "ph": rnd.uniform(0, 6), "base": tint})
        else:
            self._fx = "none"

    def _animate_particles(self) -> None:
        w, h = self.winfo_width(), self.winfo_height()
        top, bottom = sc(14), h - sc(14)
        if self._fx == "rain":
            for p in self._particles:
                p["y"] += p["sp"]
                p["x"] -= p["sp"] * 0.28
                if p["y"] > bottom or p["x"] < sc(24):
                    p["y"], p["x"] = top, random.uniform(sc(40), w - sc(24))
                self.coords(p["i"], p["x"], p["y"], p["x"] - p["ln"] * 0.28, p["y"] + p["ln"])
        elif self._fx == "snow":
            for p in self._particles:
                p["y"] += p["sp"]
                x = p["x"] + math.sin(self._phase * 1.4 + p["ph"]) * sc(14)
                if p["y"] > bottom:
                    p["y"], p["x"] = top, random.uniform(sc(24), w - sc(24))
                r = p["r"]
                self.coords(p["i"], x - r, p["y"] - r, x + r, p["y"] + r)
        elif self._fx == "stars":
            for p in self._particles:
                k = 0.5 + 0.5 * math.sin(self._phase * 1.8 + p["ph"])
                self.itemconfigure(p["i"], fill=blend(p["base"], "#FFFFFF", 0.35 + 0.65 * k))

    # ------------------------------------------------------------------ animation loop
    def _tick(self) -> None:
        try:
            if not self.winfo_exists():
                return
            self._tick_id = self.after(FRAME_MS, self._tick)
            if not self._data or not self._icon_item or not self.winfo_ismapped():
                return
            self._phase += 0.075
            photo = ImageTk.PhotoImage(render_icon(self._kind, self._icon_px, self._phase, WHITE, "#D3DEEC", ss=2))
            self.itemconfigure(self._icon_item, image=photo)
            self._icon_photo = photo
            self._animate_particles()
        except tk.TclError:
            self._tick_id = None

    def _on_destroy(self, _e=None) -> None:
        if self._tick_id:
            try:
                self.after_cancel(self._tick_id)
            except Exception:  # noqa: BLE001
                pass
            self._tick_id = None
