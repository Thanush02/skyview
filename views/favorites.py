"""Favourite cities as a live multi-location dashboard."""
from __future__ import annotations

from tkinter import messagebox
from typing import Dict

import customtkinter as ctk

from components.glyphs import glyph
from components.ui import Card, IconButton, bind_click, font
from components.weather_icons import ctk_icon
from database import database
from models.weather import Location, WeatherData
from services import weather_service
from utils.units import Units
from utils.weather_codes import get_description, icon_kind
from views.base import BaseView


class FavoriteCard(Card):
    def __init__(self, parent, colors: dict, fav: dict, on_open, on_remove):
        super().__init__(parent, colors, radius=20)
        self._c, self.fav = colors, fav
        self.location = Location(name=fav["name"], country=fav["country"], latitude=fav["latitude"],
                                 longitude=fav["longitude"], admin1=fav.get("admin1", ""))
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=(16, 0))
        titles = ctk.CTkFrame(top, fg_color="transparent")
        titles.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(titles, text=fav["name"], font=font(18, "bold"), text_color=colors["text"], anchor="w").pack(anchor="w")
        sub = ", ".join(p for p in (fav.get("admin1"), fav["country"]) if p and p != fav["name"])
        ctk.CTkLabel(titles, text=sub or " ", font=font(12), text_color=colors["text_muted"], anchor="w").pack(anchor="w")
        self.remove_btn = ctk.CTkButton(top, text="", image=glyph("x", 14, colors["text_muted"]), width=30, height=30,
                                        corner_radius=10, fg_color="transparent", hover_color=colors["surface_alt"],
                                        command=lambda: on_remove(self))
        self.remove_btn.pack(side="right")

        mid = ctk.CTkFrame(self, fg_color="transparent")
        mid.pack(fill="x", padx=18, pady=(8, 0))
        self.temp = ctk.CTkLabel(mid, text="—", font=font(40, "bold"), text_color=colors["text"])
        self.temp.pack(side="left")
        self.icon = ctk.CTkLabel(mid, text="", image=ctk_icon("cloud", 64, colors))
        self.icon.pack(side="right")
        self.cond = ctk.CTkLabel(self, text="Loading…", font=font(14, "bold"), text_color=colors["text_muted"], anchor="w")
        self.cond.pack(fill="x", padx=20)
        self.meta = ctk.CTkLabel(self, text=" ", font=font(12), text_color=colors["text_muted"], anchor="w")
        self.meta.pack(fill="x", padx=20, pady=(2, 16))

        enter = lambda: self.configure(border_color=colors["accent"])
        leave = lambda: self.configure(border_color=colors["border"])
        for w in (self, top, titles, mid) + tuple(titles.winfo_children()) + (self.temp, self.icon, self.cond, self.meta):
            bind_click(w, lambda: on_open(self), enter, leave)
        self.remove_btn.configure(cursor="arrow")
        self.remove_btn.bind("<Button-1>", lambda e: "break")

    def set_weather(self, data: WeatherData, units: Units) -> None:
        cur = data.current
        self.temp.configure(text=units.temp_short(cur.temperature) + units.temp_symbol[1:])
        self.icon.configure(image=ctk_icon(icon_kind(cur.weather_code, cur.is_day), 64, self._c))
        self.cond.configure(text=get_description(cur.weather_code), text_color=self._c["text"])
        t = data.today
        hl = f"H {units.temp_short(t.temp_max)}  L {units.temp_short(t.temp_min)}   ·   " if t else ""
        self.meta.configure(text=f"{hl}Humidity {cur.humidity:.0f}%   ·   {units.wind_text(cur.wind_speed)}")

    def set_error(self, msg: str) -> None:
        self.cond.configure(text=msg, text_color=self._c["danger"])
        self.temp.configure(text="—")


class FavoritesView(BaseView):
    COLS = 3

    def __init__(self, parent, app, colors):
        super().__init__(parent, app, colors)
        c = colors
        self._token = 0
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=32, pady=(30, 14))
        titles = ctk.CTkFrame(head, fg_color="transparent")
        titles.pack(side="left")
        ctk.CTkLabel(titles, text="Favorite cities", font=font(28, "bold"), text_color=c["text"]).pack(anchor="w")
        self._sub = ctk.CTkLabel(titles, text="", font=font(14), text_color=c["text_muted"])
        self._sub.pack(anchor="w")
        IconButton(head, c, "refresh", lambda: self.reload(force=True), box=48, tooltip="Refresh all").pack(side="right")
        self.scroll = ctk.CTkScrollableFrame(self, fg_color="transparent", corner_radius=0,
                                             scrollbar_button_color=c["border"], scrollbar_button_hover_color=c["text_muted"])
        self.scroll.grid(row=1, column=0, sticky="nsew", padx=(20, 14))
        for i in range(self.COLS):
            self.scroll.columnconfigure(i, weight=1, uniform="fav")
        self._cards: Dict[int, FavoriteCard] = {}

    def on_show(self) -> None:
        self.reload()

    def reload(self, force: bool = False) -> None:
        self._token += 1
        token = self._token
        for w in self.scroll.winfo_children():
            w.destroy()
        self._cards.clear()
        favs = database.get_favorites()
        n = len(favs)
        self._sub.configure(text=f"{n} saved location{'s' if n != 1 else ''} · live conditions" if n else "Nothing saved yet")
        c = self.c
        if not favs:
            card = Card(self.scroll, c, radius=24)
            card.grid(row=0, column=0, columnspan=self.COLS, sticky="ew", padx=12, pady=8)
            ctk.CTkLabel(card, text="", image=glyph("star", 44, c["warning"])).pack(pady=(44, 8))
            ctk.CTkLabel(card, text="No favorites yet", font=font(20, "bold"), text_color=c["text"]).pack()
            ctk.CTkLabel(card, text="Search for a city and press the star to pin it here for a live overview.",
                         font=font(14), text_color=c["text_muted"]).pack(pady=(4, 20))
            ctk.CTkButton(card, text="Search a city", height=42, corner_radius=12, font=font(14, "bold"),
                          fg_color=c["accent"], hover_color=c["accent_hover"], text_color=c["on_accent"],
                          command=lambda: self.app.show_view("dashboard", focus_search=True)).pack(pady=(0, 44))
            return
        for i, fav in enumerate(favs):
            card = FavoriteCard(self.scroll, c, fav, self._open, self._remove)
            card.grid(row=i // self.COLS, column=i % self.COLS, sticky="nsew", padx=6, pady=6)
            self._cards[fav["id"]] = card
            self.app.runner.submit(
                weather_service.fetch_weather, card.location, force,
                on_success=lambda d, card=card, t=token: self._loaded(card, d, t),
                on_error=lambda e, card=card, t=token: self._failed(card, e, t),
                channel=f"fav-{fav['id']}")

    def _loaded(self, card: FavoriteCard, data: WeatherData, token: int) -> None:
        if token == self._token and card.winfo_exists():
            card.set_weather(data, self.app.units)

    def _failed(self, card: FavoriteCard, err: Exception, token: int) -> None:
        if token == self._token and card.winfo_exists():
            card.set_error("Offline" if isinstance(err, weather_service.NetworkError) else "Unavailable")

    def _open(self, card: FavoriteCard) -> None:
        self.app.search_city(card.location)

    def _remove(self, card: FavoriteCard) -> None:
        if messagebox.askyesno("Remove favorite", f"Remove {card.location.name} from your favorites?", parent=self.winfo_toplevel()):
            database.remove_favorite_city(card.fav["latitude"], card.fav["longitude"])
            self.app.toast.show(f"Removed {card.location.name}", "info")
            self.app.dashboard.update_favorite_button()
            self.reload()
