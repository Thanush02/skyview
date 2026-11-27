"""Offline stand-in for the Open-Meteo APIs, used by the test-suite and for demo mode.

Run the app against it with:   python demo_offline.py
"""
from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

CITIES = [
    {"name": "Chennai", "admin1": "Tamil Nadu", "country": "India", "latitude": 13.0878, "longitude": 80.2785, "tz": 19800, "tzname": "Asia/Kolkata", "base": 28, "code": 3},
    {"name": "London", "admin1": "England", "country": "United Kingdom", "latitude": 51.5085, "longitude": -0.1257, "tz": 0, "tzname": "Europe/London", "base": 9, "code": 61},
    {"name": "Tokyo", "admin1": "Tokyo", "country": "Japan", "latitude": 35.6895, "longitude": 139.6917, "tz": 32400, "tzname": "Asia/Tokyo", "base": 16, "code": 1},
    {"name": "New York", "admin1": "New York", "country": "United States", "latitude": 40.7143, "longitude": -74.006, "tz": -18000, "tzname": "America/New_York", "base": 7, "code": 2},
    {"name": "Berlin", "admin1": "Berlin", "country": "Germany", "latitude": 52.5244, "longitude": 13.4105, "tz": 3600, "tzname": "Europe/Berlin", "base": 3, "code": 71},
    {"name": "Dubai", "admin1": "Dubai", "country": "United Arab Emirates", "latitude": 25.0657, "longitude": 55.17128, "tz": 14400, "tzname": "Asia/Dubai", "base": 33, "code": 0},
    {"name": "Newcastle", "admin1": "England", "country": "United Kingdom", "latitude": 54.9778, "longitude": -1.6178, "tz": 0, "tzname": "Europe/London", "base": 6, "code": 95},
    {"name": "Nairobi", "admin1": "Nairobi Area", "country": "Kenya", "latitude": -1.2833, "longitude": 36.8167, "tz": 10800, "tzname": "Africa/Nairobi", "base": 22, "code": 45},
]


class FakeResponse:
    def __init__(self, payload, status=200):
        self._payload, self.status_code = payload, status

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests
            err = requests.exceptions.HTTPError(f"{self.status_code}")
            err.response = self
            raise err

    def json(self):
        return self._payload


def _nearest(lat, lon):
    return min(CITIES, key=lambda c: (c["latitude"] - lat) ** 2 + (c["longitude"] - lon) ** 2)


def _geocode(params):
    q = params.get("name", "").lower()
    res = [{"name": c["name"], "admin1": c["admin1"], "country": c["country"],
            "latitude": c["latitude"], "longitude": c["longitude"], "timezone": c["tzname"]}
           for c in CITIES if c["name"].lower().startswith(q) or q in c["name"].lower()]
    return {"results": res[: int(params.get("count", 5))]} if res else {"generationtime_ms": 0.3}


def _forecast(params):
    c = _nearest(float(params["latitude"]), float(params["longitude"]))
    offset = c["tz"]
    now = (datetime.now(timezone.utc) + timedelta(seconds=offset)).replace(tzinfo=None)
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    times = [start + timedelta(hours=i) for i in range(24 * 7)]
    fmt = lambda t: t.strftime("%Y-%m-%dT%H:%M")

    def temp(t):
        return c["base"] + 4.5 * math.sin((t.hour - 9) / 24 * 2 * math.pi) + 1.2 * math.sin(t.toordinal())

    def is_day(t):
        return 1 if 6 <= t.hour < 18 else 0

    def code(t):
        base = c["code"]
        if base in (61, 71, 95):
            return base if (t.hour // 5) % 2 == 0 else (3 if base == 61 else 3)
        return base

    hourly = {
        "time": [fmt(t) for t in times],
        "temperature_2m": [round(temp(t), 1) for t in times],
        "apparent_temperature": [round(temp(t) + 2.5, 1) for t in times],
        "precipitation_probability": [int(max(0, min(100, 40 + 45 * math.sin(i / 5)))) for i, t in enumerate(times)],
        "precipitation": [round(max(0, math.sin(i / 5)) * 0.8, 1) for i, t in enumerate(times)],
        "weather_code": [code(t) for t in times],
        "wind_speed_10m": [round(10 + 6 * math.sin(i / 7), 1) for i, t in enumerate(times)],
        "relative_humidity_2m": [int(70 + 15 * math.sin(i / 9)) for i, t in enumerate(times)],
        "visibility": [24000 if c["code"] != 45 else 800 for _ in times],
        "uv_index": [round(max(0, 9 * math.sin((t.hour - 6) / 12 * math.pi)), 1) if 6 <= t.hour <= 18 else 0 for t in times],
        "is_day": [is_day(t) for t in times],
    }
    days = [start.date() + timedelta(days=i) for i in range(7)]
    daily = {
        "time": [d.isoformat() for d in days],
        "weather_code": [[c["code"], 2, 3, 61, 80, 1, 0][i % 7] for i in range(7)],
        "temperature_2m_max": [round(c["base"] + 4 + 2 * math.sin(i), 1) for i in range(7)],
        "temperature_2m_min": [round(c["base"] - 4 + 1.5 * math.sin(i), 1) for i in range(7)],
        "sunrise": [fmt(datetime.combine(d, datetime.min.time()) + timedelta(hours=6, minutes=2 + i)) for i, d in enumerate(days)],
        "sunset": [fmt(datetime.combine(d, datetime.min.time()) + timedelta(hours=17, minutes=41 - i)) for i, d in enumerate(days)],
        "uv_index_max": [round(8 - i * 0.7, 1) for i in range(7)],
        "precipitation_probability_max": [[20, 35, 60, 85, 70, 15, 5][i] for i in range(7)],
        "precipitation_sum": [round([0.2, 1.4, 4.0, 12.5, 6.8, 0.0, 0.0][i], 1) for i in range(7)],
        "wind_speed_10m_max": [round(18 + 4 * math.sin(i), 1) for i in range(7)],
    }
    cur_t = now.replace(minute=(now.minute // 15) * 15, second=0, microsecond=0)
    current = {
        "time": fmt(cur_t), "interval": 900,
        "temperature_2m": round(temp(now), 1), "relative_humidity_2m": 79,
        "apparent_temperature": round(temp(now) + 3.4, 1), "is_day": is_day(now),
        "precipitation": 0.4 if c["code"] in (61, 95) else 0.0, "weather_code": c["code"], "cloud_cover": 87,
        "pressure_msl": 1014.2, "wind_speed_10m": 10.4, "wind_direction_10m": 63, "wind_gusts_10m": 24.1,
        "dew_point_2m": round(temp(now) - 4.2, 1),
    }
    return {"latitude": c["latitude"], "longitude": c["longitude"], "utc_offset_seconds": offset,
            "timezone": c["tzname"], "current": current, "hourly": hourly, "daily": daily}


def _air(params):
    c = _nearest(float(params["latitude"]), float(params["longitude"]))
    aqi = {"Chennai": 87, "London": 41, "Tokyo": 38, "New York": 55, "Berlin": 62, "Dubai": 158, "Newcastle": 33, "Nairobi": 112}[c["name"]]
    return {"current": {"us_aqi": aqi, "pm10": 31.2, "pm2_5": 18.4, "ozone": 62.0, "nitrogen_dioxide": 14.3}}


def fake_get(url, params=None, timeout=None, **_kw):
    host = urlparse(url).netloc
    params = params or {}
    if host.startswith("geocoding"):
        return FakeResponse(_geocode(params))
    if host.startswith("air-quality"):
        return FakeResponse(_air(params))
    if host.startswith("api.open-meteo"):
        return FakeResponse(_forecast(params))
    if "ipapi" in host:
        c = CITIES[0]
        return FakeResponse({"city": c["name"], "region": c["admin1"], "country_name": c["country"],
                             "latitude": c["latitude"], "longitude": c["longitude"], "timezone": c["tzname"]})
    return FakeResponse({}, 404)


def install():
    """Route all weather_service HTTP traffic to the fake API."""
    from services import weather_service
    weather_service._session.get = fake_get
