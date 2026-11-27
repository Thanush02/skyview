"""WMO weather-code lookup -> description, icon kind and sky theme."""
from __future__ import annotations

# code: (description, family)
_WMO = {
    0: ("Clear sky", "clear"),
    1: ("Mainly clear", "clear"),
    2: ("Partly cloudy", "partly"),
    3: ("Overcast", "cloud"),
    45: ("Fog", "fog"),
    48: ("Rime fog", "fog"),
    51: ("Light drizzle", "rain"),
    53: ("Drizzle", "rain"),
    55: ("Dense drizzle", "rain"),
    56: ("Freezing drizzle", "rain"),
    57: ("Heavy freezing drizzle", "rain"),
    61: ("Light rain", "rain"),
    63: ("Rain", "rain"),
    65: ("Heavy rain", "rain"),
    66: ("Freezing rain", "rain"),
    67: ("Heavy freezing rain", "rain"),
    71: ("Light snow", "snow"),
    73: ("Snow", "snow"),
    75: ("Heavy snow", "snow"),
    77: ("Snow grains", "snow"),
    80: ("Light showers", "rain"),
    81: ("Showers", "rain"),
    82: ("Violent showers", "rain"),
    85: ("Snow showers", "snow"),
    86: ("Heavy snow showers", "snow"),
    95: ("Thunderstorm", "thunder"),
    96: ("Thunderstorm with hail", "thunder"),
    99: ("Severe thunderstorm with hail", "thunder"),
}


def get_description(code: int) -> str:
    return _WMO.get(int(code), ("Unknown", "cloud"))[0]


def family(code: int) -> str:
    return _WMO.get(int(code), ("Unknown", "cloud"))[1]


def icon_kind(code: int, is_day: bool = True) -> str:
    """One of: sun, moon, partly_day, partly_night, cloud, fog, rain, snow, thunder."""
    fam = family(code)
    if fam == "clear":
        return "sun" if is_day else "moon"
    if fam == "partly":
        return "partly_day" if is_day else "partly_night"
    return fam


def sky_theme(code: int, is_day: bool = True) -> str:
    """Key into config.settings.GRADIENTS."""
    fam = family(code)
    if fam == "clear" or fam == "partly":
        return "clear_day" if is_day else "clear_night"
    if fam == "cloud":
        return "cloud_day" if is_day else "cloud_night"
    if fam == "rain":
        return "rain_day" if is_day else "rain_night"
    if fam == "thunder":
        return "storm"
    return fam  # snow, fog


def is_precipitating(code: int) -> bool:
    return family(code) in ("rain", "snow", "thunder")
