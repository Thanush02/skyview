"""Open-Meteo geocoding, forecast and air-quality access (no API key needed).

`fetch_weather` is the single entry point used by the UI. It:
  * geocodes a city name when given a string,
  * reuses a fresh in-memory copy (10 min TTL) unless `force=True`,
  * falls back to the last stored copy when the network is down (offline mode).
"""
from __future__ import annotations

import json
import logging
import threading
import time
from datetime import date, datetime, timezone
from typing import List, Optional, Union

import requests

from config import settings as S
from database import database
from models.weather import (AirQuality, CurrentWeather, DailyForecast, HourlyForecast,
                            Location, WeatherData)

logger = logging.getLogger(__name__)

_session = requests.Session()
_session.headers.update({"User-Agent": f"{S.APP_NAME}/{S.APP_VERSION} (desktop weather app)"})

_mem_cache: dict = {}          # key -> (monotonic_time, payload dict)
_cache_lock = threading.Lock()


class WeatherServiceError(Exception):
    """A problem with a user-friendly message."""


class CityNotFoundError(WeatherServiceError):
    pass


class NetworkError(WeatherServiceError):
    """Connection failure / timeout (the offline fallback applies)."""


# --------------------------------------------------------------------------
# HTTP
# --------------------------------------------------------------------------
def _get_json(url: str, params: dict) -> dict:
    try:
        resp = _session.get(url, params=params, timeout=S.REQUEST_TIMEOUT)
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.Timeout as exc:
        raise NetworkError("The weather service took too long to respond. Please try again.") from exc
    except requests.exceptions.ConnectionError as exc:
        raise NetworkError("No internet connection. Check your network and try again.") from exc
    except requests.exceptions.HTTPError as exc:
        code = exc.response.status_code if exc.response is not None else "?"
        raise WeatherServiceError(f"The weather service returned an error (HTTP {code}).") from exc
    except ValueError as exc:
        raise WeatherServiceError("The weather service sent an unexpected response.") from exc
    except requests.exceptions.RequestException as exc:
        raise NetworkError("Could not reach the weather service.") from exc


# --------------------------------------------------------------------------
# Geocoding
# --------------------------------------------------------------------------
def _location_from_result(r: dict) -> Location:
    return Location(
        name=r.get("name", "Unknown"), country=r.get("country", "") or "",
        latitude=float(r["latitude"]), longitude=float(r["longitude"]),
        admin1=r.get("admin1", "") or "", timezone=r.get("timezone", "") or "",
    )


def search_locations(query: str, count: int = S.AUTOCOMPLETE_MAX) -> List[Location]:
    query = (query or "").strip()
    if len(query) < 2:
        return []
    data = _get_json(S.GEOCODING_URL, {"name": query, "count": count, "language": "en", "format": "json"})
    results = []
    for r in data.get("results") or []:
        try:
            results.append(_location_from_result(r))
        except (KeyError, TypeError, ValueError):
            continue
    return results


def geocode(name: str) -> Location:
    found = search_locations(name, count=1)
    if not found:
        raise CityNotFoundError(f"Couldn't find a city called “{name.strip()}”. Check the spelling and try again.")
    return found[0]


def locate_by_ip() -> Location:
    """Approximate the user's location from their IP address (only on explicit request)."""
    data = _get_json(S.IP_GEO_URL, {})
    try:
        return Location(name=data["city"], country=data.get("country_name", ""),
                        latitude=float(data["latitude"]), longitude=float(data["longitude"]),
                        admin1=data.get("region", "") or "", timezone=data.get("timezone", "") or "")
    except (KeyError, TypeError, ValueError) as exc:
        raise WeatherServiceError("Couldn't determine your location automatically.") from exc


# --------------------------------------------------------------------------
# Forecast
# --------------------------------------------------------------------------
_CURRENT_VARS = ("temperature_2m,relative_humidity_2m,apparent_temperature,is_day,precipitation,"
                 "weather_code,cloud_cover,pressure_msl,wind_speed_10m,wind_direction_10m,"
                 "wind_gusts_10m,dew_point_2m")
_HOURLY_VARS = ("temperature_2m,apparent_temperature,precipitation_probability,precipitation,"
                "weather_code,wind_speed_10m,relative_humidity_2m,visibility,uv_index,is_day")
_DAILY_VARS = ("weather_code,temperature_2m_max,temperature_2m_min,sunrise,sunset,uv_index_max,"
               "precipitation_probability_max,precipitation_sum,wind_speed_10m_max")


def _fetch_raw(loc: Location) -> dict:
    forecast = _get_json(S.FORECAST_URL, {
        "latitude": loc.latitude, "longitude": loc.longitude,
        "current": _CURRENT_VARS, "hourly": _HOURLY_VARS, "daily": _DAILY_VARS,
        "timezone": "auto", "forecast_days": 7, "wind_speed_unit": "kmh",
    })
    if "current" not in forecast or "hourly" not in forecast or "daily" not in forecast:
        raise WeatherServiceError("The weather service sent incomplete data.")
    air = None
    try:
        air = _get_json(S.AIR_QUALITY_URL, {
            "latitude": loc.latitude, "longitude": loc.longitude,
            "current": "us_aqi,pm10,pm2_5,ozone,nitrogen_dioxide", "timezone": "auto"})
    except WeatherServiceError:
        logger.info("Air-quality data unavailable for %s", loc.label)
    return {"location": loc.to_dict(), "forecast": forecast, "air": air,
            "fetched_at": datetime.now(timezone.utc).isoformat()}


def _num(v, default: float = 0.0) -> float:
    try:
        return default if v is None else float(v)
    except (TypeError, ValueError):
        return default


def _at(seq, i, default=None):
    try:
        return seq[i]
    except (IndexError, TypeError):
        return default


def parse_weather(payload: dict, offline: bool = False) -> WeatherData:
    """Turn the stored payload into model objects (raises WeatherServiceError on bad data)."""
    try:
        loc = Location.from_dict(payload["location"])
        fc = payload["forecast"]
        offset = int(fc.get("utc_offset_seconds", 0))
        cur, hr, dy = fc["current"], fc["hourly"], fc["daily"]

        times = [datetime.fromisoformat(t) for t in hr["time"]]
        cur_time = datetime.fromisoformat(cur["time"])
        idx = 0
        floor = cur_time.replace(minute=0, second=0, microsecond=0)
        for i, t in enumerate(times):
            if t >= floor:
                idx = i
                break

        hourly = [HourlyForecast(
            time=t,
            temperature=_num(_at(hr["temperature_2m"], i)),
            feels_like=_num(_at(hr.get("apparent_temperature"), i)),
            precipitation_probability=_num(_at(hr.get("precipitation_probability"), i)),
            precipitation=_num(_at(hr.get("precipitation"), i)),
            weather_code=int(_num(_at(hr.get("weather_code"), i))),
            wind_speed=_num(_at(hr.get("wind_speed_10m"), i)),
            humidity=_num(_at(hr.get("relative_humidity_2m"), i)),
            is_day=bool(_at(hr.get("is_day"), i, 1)),
        ) for i, t in enumerate(times)]

        current = CurrentWeather(
            temperature=_num(cur["temperature_2m"]), feels_like=_num(cur.get("apparent_temperature")),
            humidity=_num(cur.get("relative_humidity_2m")), wind_speed=_num(cur.get("wind_speed_10m")),
            wind_direction=_num(cur.get("wind_direction_10m")), wind_gusts=_num(cur.get("wind_gusts_10m")),
            pressure=_num(cur.get("pressure_msl"), 1013), cloud_cover=_num(cur.get("cloud_cover")),
            precipitation=_num(cur.get("precipitation")), weather_code=int(_num(cur.get("weather_code"))),
            is_day=bool(cur.get("is_day", 1)),
            visibility_km=_num(_at(hr.get("visibility"), idx), 10000) / 1000.0,
            uv_index=_num(_at(hr.get("uv_index"), idx)), dew_point=_num(cur.get("dew_point_2m")),
        )

        daily = []
        for i, d in enumerate(dy["time"]):
            sr, ss = _at(dy.get("sunrise"), i), _at(dy.get("sunset"), i)
            daily.append(DailyForecast(
                date=date.fromisoformat(d),
                weather_code=int(_num(_at(dy.get("weather_code"), i))),
                temp_max=_num(_at(dy["temperature_2m_max"], i)), temp_min=_num(_at(dy["temperature_2m_min"], i)),
                sunrise=datetime.fromisoformat(sr) if sr else None,
                sunset=datetime.fromisoformat(ss) if ss else None,
                uv_index_max=_num(_at(dy.get("uv_index_max"), i)),
                precipitation_probability=_num(_at(dy.get("precipitation_probability_max"), i)),
                precipitation_sum=_num(_at(dy.get("precipitation_sum"), i)),
                wind_speed_max=_num(_at(dy.get("wind_speed_10m_max"), i)),
            ))

        aq = None
        air = payload.get("air")
        if air and air.get("current") and air["current"].get("us_aqi") is not None:
            a = air["current"]
            aq = AirQuality(us_aqi=_num(a.get("us_aqi")), pm2_5=_num(a.get("pm2_5")), pm10=_num(a.get("pm10")),
                            ozone=_num(a.get("ozone")), no2=_num(a.get("nitrogen_dioxide")))

        fetched = datetime.fromisoformat(payload["fetched_at"])
        return WeatherData(location=loc, current=current, hourly=hourly, daily=daily, air_quality=aq,
                           utc_offset_seconds=offset, fetched_at=fetched, offline=offline)
    except WeatherServiceError:
        raise
    except (KeyError, TypeError, ValueError, IndexError) as exc:
        raise WeatherServiceError("The weather data could not be understood.") from exc


def fetch_weather(target: Union[str, Location], force: bool = False) -> WeatherData:
    """Fetch weather for a city name or a Location. Raises WeatherServiceError."""
    if isinstance(target, str):
        try:
            loc = geocode(target)
        except NetworkError:
            known = database.find_known_location(target)      # offline: reuse a place we already know
            if not known:
                raise
            loc = Location(name=known["city_name"], country=known["country"], admin1=known.get("admin1", ""),
                           latitude=known["latitude"], longitude=known["longitude"])
    else:
        loc = target
    key = loc.key

    if not force:
        with _cache_lock:
            hit = _mem_cache.get(key)
        if hit and time.monotonic() - hit[0] < S.CACHE_TTL_SECONDS:
            try:
                return parse_weather(hit[1])
            except WeatherServiceError:
                pass

    try:
        payload = _fetch_raw(loc)
        data = parse_weather(payload)
    except NetworkError:
        stored = database.load_cache(key)
        if stored:
            try:
                data = parse_weather(json.loads(stored), offline=True)
                logger.warning("Offline - serving cached weather for %s", loc.label)
                return data
            except (ValueError, WeatherServiceError):
                pass
        raise

    with _cache_lock:
        _mem_cache[key] = (time.monotonic(), payload)
    database.save_cache(key, json.dumps(payload))
    return data


def clear_memory_cache() -> None:
    with _cache_lock:
        _mem_cache.clear()
