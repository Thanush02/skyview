"""Headless end-to-end smoke test. Run:  xvfb-run -s "-screen 0 1500x1000x24" python tests/ui_smoke.py OUTDIR"""
import os
import sys
import tempfile
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp())
OUT.mkdir(parents=True, exist_ok=True)

from config import settings as S

S.DATA_DIR = Path(tempfile.mkdtemp(prefix="skyview_test_"))
S.DB_PATH = S.DATA_DIR / "t.db"
from tests import mock_api

mock_api.install()

from PIL import ImageGrab

import main as appmod

errors = []


def pump(app, secs=0.6):
    end = time.time() + secs
    while time.time() < end:
        app.update()
        time.sleep(0.02)


def shot(app, name):
    app.update()
    x, y, w, h = app.winfo_rootx(), app.winfo_rooty(), app.winfo_width(), app.winfo_height()
    ImageGrab.grab(bbox=(x, y, x + w, y + h), xdisplay=os.environ.get("DISPLAY")).save(OUT / f"{name}.png")
    print("shot", name)


def step(name, fn):
    try:
        fn()
        print("OK  ", name)
    except Exception:
        errors.append(name)
        print("FAIL", name)
        traceback.print_exc()


def main():
    app = appmod.SkyViewApp()
    app.geometry("1320x860+0+0")
    # capture Tk callback exceptions
    app.report_callback_exception = lambda *a: (errors.append("tk-callback"), traceback.print_exception(*a))
    pump(app, 0.8)
    step("welcome", lambda: shot(app, "01_welcome"))

    def search_london():
        app.dashboard.search.set_text("lon")
        app.dashboard.search._request()
        pump(app, 0.8)
        shot(app, "02_autocomplete")
        app.search_city("London")
        pump(app, 1.5)
    step("search London (rain)", search_london)
    step("dashboard top", lambda: shot(app, "03_dashboard_london"))

    def scroll_shots():
        canvas = app.dashboard.scroll._parent_canvas
        for i, frac in enumerate((0.33, 0.66, 1.0)):
            canvas.yview_moveto(frac)
            pump(app, 0.5)
            shot(app, f"04_dash_scroll{i}")
        canvas.yview_moveto(0)
    step("dashboard scroll", scroll_shots)

    def chart_tabs():
        for t in ("Rain chance", "Wind", "Humidity", "Temperature"):
            app.dashboard._set_chart(t)
            pump(app, 0.2)
    step("chart tabs", chart_tabs)

    def other_cities():
        for city in ("Tokyo", "Chennai", "Newcastle", "Berlin"):
            app.search_city(city)
            pump(app, 1.2)
            shot(app, f"05_city_{city}")
    step("other cities", other_cities)

    def favs():
        app.search_city("Dubai")
        pump(app, 1.0)
        app.toggle_favorite()
        for c in ("London", "Tokyo", "Chennai"):
            app.search_city(c)
            pump(app, 0.8)
            app.toggle_favorite()
        app.show_view("favorites")
        pump(app, 1.5)
        shot(app, "06_favorites")
    step("favorites", favs)

    def hist():
        app.show_view("history")
        pump(app, 0.6)
        shot(app, "07_search_history")
        app.show_view("whistory")
        pump(app, 0.8)
        shot(app, "08_weather_history")
    step("histories", hist)

    def settings_view():
        app.show_view("settings")
        pump(app, 0.6)
        shot(app, "09_settings")
        app.views = None
    step("settings", settings_view)

    def dark_and_units():
        s = app._views["settings"]
        s._theme.set("Dark"); s._temp.set("Fahrenheit"); s._wind.set("mph"); s._press.set("inHg")
        s._city.delete(0, "end"); s._city.insert(0, "Tokyo")
        s._save()
        pump(app, 1.0)
        app.show_view("dashboard")
        pump(app, 1.0)
        shot(app, "10_dark_dashboard")
        app.dashboard.scroll._parent_canvas.yview_moveto(0.5)
        pump(app, 0.5)
        shot(app, "11_dark_scroll")
        app.show_view("favorites"); pump(app, 1.2); shot(app, "12_dark_favorites")
        app.show_view("settings"); pump(app, 0.5); shot(app, "13_dark_settings")
    step("dark mode + imperial units", dark_and_units)

    def collapse():
        app.sidebar.toggle()
        app.show_view("dashboard")
        pump(app, 0.8)
        shot(app, "14_collapsed")
        app.sidebar.toggle()
    step("sidebar collapse", collapse)

    def errors_flow():
        import requests
        from services import weather_service as ws
        app.search_city("zzzzqq")
        pump(app, 1.0)
        shot(app, "15_not_found")
        app.search_city("1")
        pump(app, 0.3)
        orig = ws._session.get
        def boom(*a, **k): raise requests.exceptions.ConnectionError()
        ws._session.get = boom
        ws.clear_memory_cache()
        app.search_city("London", force=True)
        pump(app, 1.5)
        shot(app, "16_offline_cached")
        app.search_city("Nairobi")
        pump(app, 1.0)
        shot(app, "17_offline_nocache")
        ws._session.get = orig
    step("error + offline flows", errors_flow)

    def theme_toggle():
        app.toggle_theme(); pump(app, 0.8)
        app.toggle_theme(); pump(app, 0.8)
    step("theme toggle x2", theme_toggle)

    def export():
        from utils.export import export_forecast_csv, export_history_csv
        from database import database
        app.search_city("London"); pump(app, 1.0)
        export_forecast_csv(OUT / "forecast.csv", app._weather, app.units)
        export_history_csv(OUT / "history.csv", database.get_weather_history(), app.units)
        assert (OUT / "forecast.csv").stat().st_size > 500
    step("csv export", export)

    app._on_close()
    print("\nERRORS:", errors or "none")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
