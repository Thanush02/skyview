"""CSV export helpers."""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Iterable

from models.weather import WeatherData
from utils.units import Units
from utils.weather_codes import get_description


def export_forecast_csv(path: str | Path, data: WeatherData, units: Units) -> None:
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow([f"SkyView forecast for {data.location.label}"])
        w.writerow([f"Temperatures in {units.temp_symbol}, wind in {units.wind}"])
        w.writerow([])
        w.writerow(["DAILY"])
        w.writerow(["Date", "Condition", f"Max {units.temp_symbol}", f"Min {units.temp_symbol}",
                    "Rain chance %", "Rain mm", f"Max wind {units.wind}", "UV max", "Sunrise", "Sunset"])
        for d in data.daily:
            w.writerow([
                d.date.isoformat(), get_description(d.weather_code),
                round(units.temp_value(d.temp_max), 1), round(units.temp_value(d.temp_min), 1),
                round(d.precipitation_probability), round(d.precipitation_sum, 1),
                round(units.wind_value(d.wind_speed_max), 1), round(d.uv_index_max, 1),
                d.sunrise.strftime("%H:%M") if d.sunrise else "",
                d.sunset.strftime("%H:%M") if d.sunset else "",
            ])
        w.writerow([])
        w.writerow(["HOURLY"])
        w.writerow(["Time", "Condition", f"Temp {units.temp_symbol}", f"Feels like {units.temp_symbol}",
                    "Rain chance %", "Rain mm", f"Wind {units.wind}", "Humidity %"])
        for h in data.hourly:
            w.writerow([
                h.time.strftime("%Y-%m-%d %H:%M"), get_description(h.weather_code),
                round(units.temp_value(h.temperature), 1), round(units.temp_value(h.feels_like), 1),
                round(h.precipitation_probability), round(h.precipitation, 1),
                round(units.wind_value(h.wind_speed), 1), round(h.humidity),
            ])


def export_history_csv(path: str | Path, rows: Iterable[dict], units: Units) -> None:
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["Recorded at", "City", "Country", f"Temp {units.temp_symbol}",
                    f"Feels like {units.temp_symbol}", "Humidity %", f"Wind {units.wind}",
                    f"Pressure {units.pressure}", "Condition"])
        for r in rows:
            w.writerow([
                r["recorded_at"], r["city_name"], r.get("country", ""),
                round(units.temp_value(r["temperature"]), 1),
                round(units.temp_value(r["feels_like"]), 1),
                round(r["humidity"]), round(units.wind_value(r["wind_speed"]), 1),
                round(units.pressure_value(r["pressure"]), 1), r["weather_condition"],
            ])
