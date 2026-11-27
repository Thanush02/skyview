# SkyView — real-time weather desktop app

An upgraded rebuild of the *Sky-View* report project (Python · CustomTkinter · SQLite · Matplotlib · Open-Meteo).
No API key is needed.

## Run it

```bash
python -m venv venv
venv\Scripts\activate          # Windows   (macOS/Linux: source venv/bin/activate)
pip install -r requirements.txt
python main.py
```

Needs Python 3.10+ with Tk (included in the python.org Windows/macOS installers;
on Debian/Ubuntu: `sudo apt install python3-tk`).

Try it without internet: `python demo_offline.py` (uses a built-in fake weather API).
Run the tests: `python -m unittest discover -s tests -v`
Build an .exe: `pip install pyinstaller && python build_exe.py`

## What's in it (report features + upgrades)

| Report feature | In SkyView |
|---|---|
| City search + autocomplete | Debounced autocomplete, arrow-key / Enter / Esc navigation, "use my location" |
| Current weather + 24h + 7-day | Animated hero card (rain / snow / stars / lightning), proper local-time hourly strip, range-bar 7-day list |
| Detail cards | Wind compass, sun-arc with live position, AQI gauge, UV bar, humidity, pressure, visibility, cloud, precipitation, dew point |
| Favorites (add/remove, dupes blocked) | Live multi-city overview — every favorite shows current conditions |
| Search + weather history, Settings | Filterable search history, snapshot chart + table, CSV export, units (°C/°F, km/h/mph/m/s, hPa/inHg/mmHg) |
| Dark/light theme (report said yes, code said no) | Real Light / Dark / System theme, instant switch (Ctrl+T) |
| Threaded fetching + stale-result guard | `TaskRunner`: queue-based thread-safe UI callbacks with latest-wins channels |
| Error handling | Typed errors, friendly messages, **offline mode** (serves last saved forecast), cached for 10 min |
| — | Smart insights (rain soon, UV, gusts, heat/cold, AQI, storms), auto-refresh, tooltips, toasts, shortcuts |

Shortcuts: Ctrl+F search · Ctrl+D favorite · F5/Ctrl+R refresh · Ctrl+1…5 screens · Ctrl+T theme · Ctrl+Q quit.

## Layout

```
main.py            app shell, navigation, wiring
config/            constants, palettes, gradients
models/            Location, WeatherData, ... dataclasses
services/          Open-Meteo geocoding / forecast / air-quality + cache + offline fallback
database/          SQLite (favorites, history, snapshots, settings, cache)
components/        hero, sidebar, search bar, charts, cards, icons (all Pillow-drawn, anti-aliased)
views/             dashboard, favorites, history, weather history, settings
utils/             units, WMO codes, insights, validators, CSV export, thread runner
tests/             unit tests, mock API, headless UI smoke test
```
