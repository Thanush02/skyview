"""Turns raw forecast numbers into short, human 'smart insights'."""
from __future__ import annotations

from dataclasses import dataclass
from typing import List

from models.weather import WeatherData
from utils.units import Units
from utils.weather_codes import family


@dataclass
class Insight:
    level: str     # "info" | "good" | "warning" | "danger"
    title: str
    text: str


def build_insights(data: WeatherData, units: Units) -> List[Insight]:
    cur = data.current
    hours = data.next_hours(24)
    out: List[Insight] = []

    # --- storms / precipitation
    storm = next((h for h in hours[:12] if family(h.weather_code) == "thunder"), None)
    if storm:
        out.append(Insight("danger", "Thunderstorm risk",
                           f"Thunderstorms possible around {storm.time.strftime('%I %p').lstrip('0')}. "
                           "Stay indoors if you can."))
    elif family(cur.weather_code) in ("rain", "snow") or cur.precipitation > 0.1:
        kind = "Snow" if family(cur.weather_code) == "snow" else "Rain"
        out.append(Insight("warning", f"{kind} right now",
                           f"{units.precip_text(cur.precipitation)} in the last hour."))
    else:
        soon = [h for h in hours[1:7] if h.precipitation_probability >= 50]
        if soon:
            h = soon[0]
            out.append(Insight("warning", "Rain likely soon",
                               f"{h.precipitation_probability:.0f}% chance around "
                               f"{h.time.strftime('%I %p').lstrip('0')} — take an umbrella."))

    # --- UV
    uv = cur.uv_index
    if cur.is_day:
        if uv >= 8:
            out.append(Insight("danger", "Very high UV",
                               f"UV index {uv:.0f}. Avoid midday sun; cover up and use SPF 50+."))
        elif uv >= 6:
            out.append(Insight("warning", "High UV",
                               f"UV index {uv:.0f}. Sunscreen and sunglasses recommended."))
        elif uv >= 3:
            out.append(Insight("info", "Moderate UV", f"UV index {uv:.0f}. Sunscreen if outside for long."))

    # --- wind
    gust = max(cur.wind_gusts, cur.wind_speed)
    if gust >= 60:
        out.append(Insight("danger", "Damaging gusts", f"Gusts up to {units.wind_text(gust)}."))
    elif gust >= 40:
        out.append(Insight("warning", "Strong wind", f"Gusts up to {units.wind_text(gust)}."))

    # --- temperature
    ap = cur.feels_like
    if ap >= 38:
        out.append(Insight("danger", "Extreme heat",
                           f"Feels like {units.temp(ap)}. Hydrate and avoid strenuous activity."))
    elif ap >= 32:
        out.append(Insight("warning", "Hot & humid" if cur.humidity >= 60 else "Hot",
                           f"Feels like {units.temp(ap)}."))
    elif ap <= -10:
        out.append(Insight("danger", "Dangerous cold", f"Feels like {units.temp(ap)}. Limit time outside."))
    elif ap <= 2:
        out.append(Insight("warning", "Near freezing", f"Feels like {units.temp(ap)}. Dress warmly."))

    if len(hours) > 6:
        delta = hours[6].temperature - hours[0].temperature
        if abs(delta) >= 7:
            word = "rise" if delta > 0 else "drop"
            out.append(Insight("info", f"Temperature {word}",
                               f"About {abs(units.temp_value(hours[6].temperature) - units.temp_value(hours[0].temperature)):.0f}"
                               f"{units.temp_symbol} {word} over the next 6 hours."))

    # --- visibility
    if cur.visibility_km and cur.visibility_km < 2:
        out.append(Insight("warning", "Low visibility", f"Only {units.distance_text(cur.visibility_km)}."))

    # --- air quality
    aq = data.air_quality
    if aq:
        if aq.us_aqi > 150:
            out.append(Insight("danger", "Poor air quality", f"AQI {aq.us_aqi:.0f} — {aq.category.lower()}."))
        elif aq.us_aqi > 100:
            out.append(Insight("warning", "Air quality", f"AQI {aq.us_aqi:.0f}. Sensitive groups should limit exertion."))
        elif aq.us_aqi <= 50:
            out.append(Insight("good", "Clean air", f"AQI {aq.us_aqi:.0f} — great for outdoor activity."))

    if not out:
        out.append(Insight("good", "Calm conditions", "Nothing notable in the next 24 hours."))
    # most severe first, keep it tidy
    order = {"danger": 0, "warning": 1, "info": 2, "good": 3}
    out.sort(key=lambda i: order[i.level])
    return out[:6]
