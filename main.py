"""SkyView — real-time weather desktop app.  Run with:  python main.py"""
from __future__ import annotations

import logging
import sys
from pathlib import Path
from tkinter import filedialog
from typing import Optional, Union

import customtkinter as ctk
from PIL import ImageTk

sys.path.insert(0, str(Path(__file__).resolve().parent))

from components import ui
from components.graphics import logo_image
from components.sidebar import Sidebar
from components.ui import Toast
from config import settings as S
from database import database
from models.weather import Location, WeatherData
from services import weather_service
from services.weather_service import CityNotFoundError, NetworkError, WeatherServiceError
from utils.export import export_forecast_csv
from utils.tasks import TaskRunner
from utils.units import Units
from utils.validators import validate_city_name
from utils.weather_codes import get_description
from views.dashboard import DashboardView
from views.favorites import FavoritesView
from views.history import SearchHistoryView, WeatherHistoryView
from views.settings import SettingsView

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("skyview")

VIEW_ORDER = ("dashboard", "favorites", "history", "whistory", "settings")


class SkyViewApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        database.initialize_database()
        self.settings = database.get_settings()
        self.units = Units.from_settings(self.settings)
        self.colors = self._resolve_theme()
        self._weather: Optional[WeatherData] = None
        self._last_target: Union[str, Location, None] = None
        self._current_view = "dashboard"
        self._sidebar_expanded = True
        self._auto_job = None
        self._views: dict = {}

        self.title(S.WINDOW_TITLE)
        self.geometry(f"{S.WINDOW_DEFAULT_WIDTH}x{S.WINDOW_DEFAULT_HEIGHT}")
        self.minsize(S.WINDOW_MIN_WIDTH, S.WINDOW_MIN_HEIGHT)
        try:
            ui.set_scale(ctk.ScalingTracker.get_window_scaling(self))
        except Exception:  # noqa: BLE001
            ui.set_scale(1.0)
        self.after(300, self._set_icon)

        self.runner = TaskRunner(self, S.MAX_WORKERS)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._build_ui()
        self._bind_shortcuts()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(350, self._startup)

    # ================================================================== theme / layout
    def _resolve_theme(self) -> dict:
        mode = self.settings.get("theme", "system")
        ctk.set_appearance_mode(mode)
        resolved = ctk.get_appearance_mode().lower() if mode == "system" else mode
        return S.THEMES["dark" if resolved == "dark" else "light"]

    def _set_icon(self) -> None:
        try:
            self._icon = ImageTk.PhotoImage(logo_image(128))
            self.iconphoto(True, self._icon)
        except Exception:  # noqa: BLE001
            logger.debug("Could not set window icon", exc_info=True)

    def _build_ui(self) -> None:
        """(Re)create all widgets with the current palette."""
        for child in list(self.winfo_children()):
            if isinstance(child, (ctk.CTkFrame,)) or child.winfo_class() in ("Frame",):
                child.destroy()
        self.configure(fg_color=self.colors["bg"])
        self.toast = Toast(self, self.colors)
        self.sidebar = Sidebar(self, self.colors, self.show_view, self.toggle_theme,
                               expanded=self._sidebar_expanded, on_toggle=self._on_sidebar_toggle)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.main = ctk.CTkFrame(self, fg_color=self.colors["bg"], corner_radius=0)
        self.main.grid(row=0, column=1, sticky="nsew")
        self.main.grid_rowconfigure(0, weight=1)
        self.main.grid_columnconfigure(0, weight=1)

        self.dashboard = DashboardView(self.main, self, self.colors)
        self._views = {
            "dashboard": self.dashboard,
            "favorites": FavoritesView(self.main, self, self.colors),
            "history": SearchHistoryView(self.main, self, self.colors),
            "whistory": WeatherHistoryView(self.main, self, self.colors),
            "settings": SettingsView(self.main, self, self.colors),
        }
        for v in self._views.values():
            v.grid(row=0, column=0, sticky="nsew")
        if self._weather:
            self.dashboard.display(self._weather, self.units)
        self.show_view(self._current_view)

    def rebuild_ui(self) -> None:
        self._build_ui()

    def _on_sidebar_toggle(self, expanded: bool) -> None:
        self._sidebar_expanded = expanded

    # ================================================================== navigation
    def show_view(self, name: str, focus_search: bool = False) -> None:
        if name not in self._views:
            return
        prev = self._views.get(self._current_view)
        if prev is not None and self._current_view != name:
            prev.on_hide()
        self._current_view = name
        view = self._views[name]
        view.tkraise()
        self.sidebar.set_active(name)
        view.on_show()
        if focus_search and name == "dashboard":
            self.dashboard.search.focus()

    def _bind_shortcuts(self) -> None:
        b = self.bind_all
        b("<Control-f>", lambda e: self.show_view("dashboard", focus_search=True))
        b("<Control-d>", lambda e: self.toggle_favorite())
        b("<Control-r>", lambda e: self.refresh())
        b("<F5>", lambda e: self.refresh())
        b("<Control-t>", lambda e: self.toggle_theme())
        b("<Control-q>", lambda e: self._on_close())
        for i, name in enumerate(VIEW_ORDER, start=1):
            b(f"<Control-Key-{i}>", lambda e, n=name: self.show_view(n))

    # ================================================================== weather flow
    def _startup(self) -> None:
        city = (self.settings.get("default_city") or "").strip()
        if city:
            self.search_city(city, record=False)
        self._schedule_auto_refresh()

    def search_city(self, target: Union[str, Location], force: bool = False, record: bool = True,
                    quiet: bool = False) -> None:
        """Look up weather for a typed city name or a chosen Location."""
        if isinstance(target, str):
            ok, msg = validate_city_name(target)
            if not ok:
                self.toast.show(msg, "warning")
                return
            target = target.strip()
        self._last_target = target
        self.show_view("dashboard")
        if not quiet:
            self.dashboard.search.set_text(target if isinstance(target, str) else target.short_label)
            self.dashboard.search.set_busy(True)
            self.dashboard.show_loading()
        self.runner.submit(
            weather_service.fetch_weather, target, force,
            on_success=lambda data: self._on_weather(data, record, quiet),
            on_error=lambda err: self._on_weather_error(err, quiet),
            channel="weather")

    def _on_weather(self, data: WeatherData, record: bool, quiet: bool) -> None:
        self._weather = data
        self._last_target = data.location
        self.dashboard.display(data, self.units)
        cur = data.current
        if record:
            loc = data.location
            database.insert_search_history(loc.name, loc.country, loc.latitude, loc.longitude, loc.admin1)
        if not data.offline:
            database.insert_weather_history(data.city, cur.temperature, cur.feels_like, cur.humidity,
                                            cur.wind_speed, cur.pressure, get_description(cur.weather_code),
                                            data.country)
        if data.offline:
            self.toast.show("Offline — showing saved data", "warning")
        elif quiet:
            self.toast.show(f"Updated {data.city}", "success", 1800)

    def _on_weather_error(self, err: Exception, quiet: bool) -> None:
        message = str(err) if isinstance(err, WeatherServiceError) else "Something went wrong while loading the weather."
        if not isinstance(err, WeatherServiceError):
            logger.error("Unexpected error", exc_info=err)
        if quiet and self._weather is not None:
            self.toast.show("Couldn't refresh — " + message, "error", 4200)
            return
        self.dashboard.show_error(message)

    def refresh(self) -> None:
        if self._weather is not None:
            self.search_city(self._weather.location, force=True, record=False, quiet=self._current_view == "dashboard" and True)
        elif self._last_target:
            self.retry()

    def retry(self) -> None:
        if self._last_target:
            self.search_city(self._last_target, force=True)

    def locate_me(self) -> None:
        self.toast.show("Finding your location…", "info", 1800)
        self.runner.submit(weather_service.locate_by_ip,
                           on_success=lambda loc: self.search_city(loc),
                           on_error=lambda e: self.toast.show(str(e) if isinstance(e, WeatherServiceError)
                                                              else "Couldn't determine your location", "error"),
                           channel="locate")

    def toggle_favorite(self) -> None:
        data = self._weather
        if not data:
            self.toast.show("Search for a city first", "info")
            return
        loc = data.location
        lat, lon = round(loc.latitude, 4), round(loc.longitude, 4)
        if database.is_favorite(lat, lon):
            database.remove_favorite_city(lat, lon)
            self.toast.show(f"Removed {loc.name} from favorites", "info")
        elif database.insert_favorite_city(loc.name, loc.country, loc.latitude, loc.longitude, loc.admin1):
            self.toast.show(f"Added {loc.name} to favorites", "success")
        self.dashboard.update_favorite_button()

    def export_forecast(self) -> None:
        data = self._weather
        if not data:
            return
        path = filedialog.asksaveasfilename(
            parent=self, defaultextension=".csv", initialfile=f"skyview_{data.city.lower().replace(' ', '_')}.csv",
            filetypes=[("CSV file", "*.csv")])
        if not path:
            return
        try:
            export_forecast_csv(path, data, self.units)
            self.toast.show("Forecast exported", "success")
        except OSError as exc:
            self.toast.show(f"Export failed: {exc.strerror or exc}", "error")

    # ================================================================== settings
    def toggle_theme(self) -> None:
        new = "light" if self.colors["mode"] == "dark" else "dark"
        self.apply_settings({**self.settings, "theme": new}, quiet=True)

    def apply_settings(self, new: dict, quiet: bool = False) -> None:
        database.save_settings(**new)
        self.settings = database.get_settings()
        self.units = Units.from_settings(self.settings)
        self.colors = self._resolve_theme()
        self._schedule_auto_refresh()
        self.rebuild_ui()
        if not quiet:
            self.toast.show("Settings saved", "success")

    def _schedule_auto_refresh(self) -> None:
        if self._auto_job:
            self.after_cancel(self._auto_job)
            self._auto_job = None
        minutes = int(self.settings.get("auto_refresh_minutes") or 0)
        if minutes > 0:
            self._auto_job = self.after(minutes * 60_000, self._auto_refresh)

    def _auto_refresh(self) -> None:
        self._auto_job = None
        if self._weather is not None:
            self.search_city(self._weather.location, force=True, record=False, quiet=True)
        self._schedule_auto_refresh()

    # ================================================================== lifecycle
    def _on_close(self) -> None:
        self.runner.shutdown()
        self.destroy()


def main() -> None:
    ctk.set_default_color_theme("blue")
    app = SkyViewApp()
    app.mainloop()


if __name__ == "__main__":
    main()
