"""Application-wide constants, colour palettes and paths."""
from __future__ import annotations

import sys
from pathlib import Path

APP_NAME = "SkyView"
APP_TAGLINE = "Real-time weather"
APP_VERSION = "3.0.0"
WINDOW_TITLE = "SkyView — Real-Time Weather"
WINDOW_DEFAULT_WIDTH = 1320
WINDOW_DEFAULT_HEIGHT = 840
WINDOW_MIN_WIDTH = 1040
WINDOW_MIN_HEIGHT = 700

# --------------------------------------------------------------------------
# Paths  (a frozen PyInstaller build keeps its data in the user's home folder)
# --------------------------------------------------------------------------
ROOT_DIR = Path(__file__).resolve().parent.parent
if getattr(sys, "frozen", False):
    DATA_DIR = Path.home() / ".skyview"
else:
    DATA_DIR = ROOT_DIR / "data"
DB_PATH = DATA_DIR / "skyview.db"

# --------------------------------------------------------------------------
# Networking
# --------------------------------------------------------------------------
GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
AIR_QUALITY_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
IP_GEO_URL = "https://ipapi.co/json/"
REQUEST_TIMEOUT = 10
CACHE_TTL_SECONDS = 600          # live data younger than this is reused
AUTOCOMPLETE_DEBOUNCE_MS = 200
AUTOCOMPLETE_MAX = 6
MAX_WORKERS = 4

# --------------------------------------------------------------------------
# Typography
# --------------------------------------------------------------------------
if sys.platform.startswith("win"):
    FONT_FAMILY = "Segoe UI"
elif sys.platform == "darwin":
    FONT_FAMILY = "Helvetica Neue"
else:
    FONT_FAMILY = "Inter"

# --------------------------------------------------------------------------
# Colour palettes
# --------------------------------------------------------------------------
LIGHT = {
    "mode": "light",
    "bg": "#F2F5FB",
    "surface": "#FFFFFF",
    "surface_alt": "#EBF0F8",
    "border": "#E1E8F3",
    "text": "#0F1B2D",
    "text_muted": "#6B7A90",
    "accent": "#2F6BFF",
    "accent_hover": "#1F55DD",
    "accent_soft": "#E4ECFF",
    "on_accent": "#FFFFFF",
    "sidebar": "#FFFFFF",
    "success": "#16A66F",
    "warning": "#F0A020",
    "danger": "#E5484D",
    "cloud": "#C3D1E4",
    "cloud_shade": "#A6B8D0",
    "glyph": "#3A4A63",
    "chart_grid": "#E6ECF5",
    "shadow": "#DDE5F1",
}

DARK = {
    "mode": "dark",
    "bg": "#0A1120",
    "surface": "#131C30",
    "surface_alt": "#1B2842",
    "border": "#22314E",
    "text": "#EAF0FB",
    "text_muted": "#8D9BB5",
    "accent": "#5B8CFF",
    "accent_hover": "#4777F2",
    "accent_soft": "#1C2C52",
    "on_accent": "#FFFFFF",
    "sidebar": "#0E1628",
    "success": "#2BC48A",
    "warning": "#F5B041",
    "danger": "#F0686C",
    "cloud": "#5E7090",
    "cloud_shade": "#46566F",
    "glyph": "#B9C5DB",
    "chart_grid": "#22314E",
    "shadow": "#070C17",
}

THEMES = {"light": LIGHT, "dark": DARK}

# Hero-card gradients keyed by sky condition: (top-left, bottom-right)
GRADIENTS = {
    "clear_day": ("#2B7FFF", "#74C6FF"),
    "clear_night": ("#0C1535", "#3B3F94"),
    "cloud_day": ("#5E7390", "#A3B5CB"),
    "cloud_night": ("#1E2735", "#4A5A72"),
    "rain_day": ("#33506F", "#6F92B3"),
    "rain_night": ("#142031", "#385069"),
    "storm": ("#241F45", "#5C4A8C"),
    "snow": ("#5E88B0", "#B9D3EA"),
    "fog": ("#78828D", "#BCC4CC"),
}

# Accent hues of the small metric tiles
HUES = {
    "feels": "#FF7A45",
    "humidity": "#14B8A6",
    "pressure": "#F59E0B",
    "visibility": "#06B6D4",
    "uv": "#F97316",
    "clouds": "#8B5CF6",
    "precip": "#3B82F6",
    "dew": "#10B981",
    "wind": "#38BDF8",
    "air": "#22C55E",
    "sun": "#F5B027",
}

DEFAULT_SETTINGS = {
    "theme": "system",
    "temperature_unit": "Celsius",
    "wind_unit": "km/h",
    "pressure_unit": "hPa",
    "default_city": "",
    "auto_refresh_minutes": 10,
}
