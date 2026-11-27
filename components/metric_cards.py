"""Dashboard detail cards: small metric tiles plus wind / sun / air-quality / UV cards."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

import customtkinter as ctk

from components.glyphs import glyph
from components.graphics import compass_image, scale_bar_image, sun_arc_image
from components.ui import Card, font
from config import settings as S
from models.weather import AirQuality, WeatherData
from utils.colors import blend
from utils.units import Units, compass_point


def _ctk_img(img, size):
    return ctk.CTkImage(light_image=img, dark_image=img, size=size)


def _tile(parent, colors: dict, glyph_name: str, hue: str, size: int = 38) -> ctk.CTkLabel:
    bg = blend(colors["surface"], hue, 0.22 if colors["mode"] == "dark" else 0.14)
    frame = ctk.CTkFrame(parent, width=size, height=size, corner_radius=12, fg_color=bg)
    frame.pack_propagate(False)
    ctk.CTkLabel(frame, text="", image=glyph(glyph_name, 20, hue)).place(relx=0.5, rely=0.5, anchor="center")
    return frame


class MetricCard(Card):
    """Icon tile + title, a big value and a muted caption."""

    def __init__(self, parent, colors: dict, title: str, glyph_name: str, hue: str):
        super().__init__(parent, colors)
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.pack(fill="x", padx=18, pady=(16, 0))
        _tile(head, colors, glyph_name, hue).pack(side="left")
        ctk.CTkLabel(head, text=title, font=font(13, "bold"), text_color=colors["text_muted"]).pack(side="left", padx=12)
        self.value = ctk.CTkLabel(self, text="—", font=font(28, "bold"), text_color=colors["text"], anchor="w")
        self.value.pack(fill="x", padx=20, pady=(12, 0))
        self.caption = ctk.CTkLabel(self, text=" ", font=font(12), text_color=colors["text_muted"], anchor="w",
                                    justify="left", wraplength=190)
        self.caption.pack(fill="x", padx=20, pady=(2, 16))

    def set(self, value: str, caption: str = " ") -> None:
        self.value.configure(text=value)
        self.caption.configure(text=caption or " ")


def uv_level(uv: float) -> tuple:
    if uv < 3:
        return "Low", "#22C55E"
    if uv < 6:
        return "Moderate", "#EAB308"
    if uv < 8:
        return "High", "#F97316"
    if uv < 11:
        return "Very high", "#EF4444"
    return "Extreme", "#A855F7"


class UVCard(MetricCard):
    def __init__(self, parent, colors: dict):
        super().__init__(parent, colors, "UV Index", "sun", S.HUES["uv"])
        self._bar = ctk.CTkLabel(self, text="")
        self._bar.pack(anchor="w", padx=20, pady=(0, 16))

    def set_uv(self, uv: float) -> None:
        label, col = uv_level(uv)
        self.set(f"{uv:.0f}", label)
        self.caption.configure(text_color=col)
        self.caption.pack_configure(pady=(2, 8))
        img = scale_bar_image(170, 16, uv, 12, [(3, "#22C55E"), (6, "#EAB308"), (8, "#F97316"), (11, "#EF4444"), (12, "#A855F7")])
        self._bar.configure(image=_ctk_img(img, (170, 16)))


class WindCard(Card):
    def __init__(self, parent, colors: dict):
        super().__init__(parent, colors)
        self._c = colors
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.pack(fill="x", padx=18, pady=(16, 0))
        _tile(head, colors, "wind", S.HUES["wind"]).pack(side="left")
        ctk.CTkLabel(head, text="Wind", font=font(13, "bold"), text_color=colors["text_muted"]).pack(side="left", padx=12)
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=18, pady=(4, 14))
        left = ctk.CTkFrame(body, fg_color="transparent")
        left.pack(side="left", fill="y", pady=(10, 0))
        self.value = ctk.CTkLabel(left, text="—", font=font(28, "bold"), text_color=colors["text"], anchor="w")
        self.value.pack(anchor="w")
        self.dir = ctk.CTkLabel(left, text=" ", font=font(13, "bold"), text_color=colors["accent"], anchor="w")
        self.dir.pack(anchor="w")
        self.gust = ctk.CTkLabel(left, text=" ", font=font(12), text_color=colors["text_muted"], anchor="w")
        self.gust.pack(anchor="w", pady=(6, 0))
        self.compass = ctk.CTkLabel(body, text="")
        self.compass.pack(side="right")

    def set_wind(self, speed_kmh: float, gust_kmh: float, deg: float, units: Units) -> None:
        self.value.configure(text=units.wind_text(speed_kmh))
        self.dir.configure(text=f"from {compass_point(deg)} · {deg:.0f}°")
        self.gust.configure(text=f"Gusts {units.wind_text(gust_kmh)}")
        img = compass_image(112, deg, self._c, self._c["accent"])
        self.compass.configure(image=_ctk_img(img, (112, 112)))


class SunCard(Card):
    def __init__(self, parent, colors: dict):
        super().__init__(parent, colors)
        self._c = colors
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.pack(fill="x", padx=18, pady=(16, 0))
        _tile(head, colors, "sunrise", S.HUES["sun"]).pack(side="left")
        ctk.CTkLabel(head, text="Sunrise & Sunset", font=font(13, "bold"), text_color=colors["text_muted"]).pack(side="left", padx=12)
        self.arc = ctk.CTkLabel(self, text="")
        self.arc.pack(pady=(4, 0))
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=22, pady=(0, 4))
        self.rise = ctk.CTkLabel(row, text="—", font=font(15, "bold"), text_color=colors["text"])
        self.rise.pack(side="left")
        self.set_lbl = ctk.CTkLabel(row, text="—", font=font(15, "bold"), text_color=colors["text"])
        self.set_lbl.pack(side="right")
        self.length = ctk.CTkLabel(self, text=" ", font=font(12), text_color=colors["text_muted"])
        self.length.pack(pady=(0, 14))

    def set_sun(self, data: WeatherData) -> None:
        today = data.today
        sr, ss = (today.sunrise, today.sunset) if today else (None, None)
        img, day = sun_arc_image(250, 108, sr, ss, data.local_now, self._c)
        self.arc.configure(image=_ctk_img(img, (250, 108)))
        fmt = lambda t: t.strftime("%I:%M %p").lstrip("0") if t else "—"
        self.rise.configure(text="↑ " + fmt(sr))
        self.set_lbl.configure(text="↓ " + fmt(ss))
        if sr and ss:
            mins = int((ss - sr).total_seconds() // 60)
            state = "Sun is up" if day else "Sun is down"
            self.length.configure(text=f"{state} · {mins // 60}h {mins % 60:02d}m of daylight")


class AirCard(Card):
    def __init__(self, parent, colors: dict):
        super().__init__(parent, colors)
        self._c = colors
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.pack(fill="x", padx=18, pady=(16, 0))
        _tile(head, colors, "leaf", S.HUES["air"]).pack(side="left")
        ctk.CTkLabel(head, text="Air Quality", font=font(13, "bold"), text_color=colors["text_muted"]).pack(side="left", padx=12)
        self.value = ctk.CTkLabel(self, text="—", font=font(28, "bold"), text_color=colors["text"], anchor="w")
        self.value.pack(fill="x", padx=20, pady=(12, 0))
        self.cat = ctk.CTkLabel(self, text=" ", font=font(13, "bold"), text_color=colors["text_muted"], anchor="w")
        self.cat.pack(fill="x", padx=20)
        self.bar = ctk.CTkLabel(self, text="")
        self.bar.pack(anchor="w", padx=20, pady=(8, 4))
        self.detail = ctk.CTkLabel(self, text=" ", font=font(12), text_color=colors["text_muted"], anchor="w")
        self.detail.pack(fill="x", padx=20, pady=(0, 14))

    def set_air(self, aq: Optional[AirQuality]) -> None:
        if aq is None:
            self.value.configure(text="N/A")
            self.cat.configure(text="Not available for this location", text_color=self._c["text_muted"])
            self.bar.configure(image=None)
            self.detail.configure(text=" ")
            return
        self.value.configure(text=f"{aq.us_aqi:.0f}  AQI")
        self.cat.configure(text=aq.category, text_color=aq.color)
        img = scale_bar_image(230, 16, aq.us_aqi, 300, [(50, "#22C55E"), (100, "#EAB308"), (150, "#F97316"),
                                                         (200, "#EF4444"), (300, "#A855F7")])
        self.bar.configure(image=_ctk_img(img, (230, 16)))
        self.detail.configure(text=f"PM2.5 {aq.pm2_5:.0f}  ·  PM10 {aq.pm10:.0f}  ·  O₃ {aq.ozone:.0f} µg/m³")
