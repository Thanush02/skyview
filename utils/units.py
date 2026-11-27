"""Unit conversion and formatting. All stored/fetched data is metric."""
from __future__ import annotations

from dataclasses import dataclass

TEMP_UNITS = ("Celsius", "Fahrenheit")
WIND_UNITS = ("km/h", "mph", "m/s")
PRESSURE_UNITS = ("hPa", "inHg", "mmHg")

_COMPASS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
            "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]


def compass_point(deg: float) -> str:
    return _COMPASS[int((deg % 360) / 22.5 + 0.5) % 16]


@dataclass
class Units:
    temperature: str = "Celsius"
    wind: str = "km/h"
    pressure: str = "hPa"

    @classmethod
    def from_settings(cls, s: dict) -> "Units":
        return cls(
            temperature=s.get("temperature_unit", "Celsius"),
            wind=s.get("wind_unit", "km/h"),
            pressure=s.get("pressure_unit", "hPa"),
        )

    # ---- temperature
    @property
    def temp_symbol(self) -> str:
        return "°F" if self.temperature == "Fahrenheit" else "°C"

    def temp_value(self, c: float) -> float:
        return c * 9 / 5 + 32 if self.temperature == "Fahrenheit" else c

    def temp(self, c: float, decimals: int = 0) -> str:
        return f"{self.temp_value(c):.{decimals}f}{self.temp_symbol}"

    def temp_short(self, c: float) -> str:
        return f"{self.temp_value(c):.0f}°"

    # ---- wind
    def wind_value(self, kmh: float) -> float:
        if self.wind == "mph":
            return kmh * 0.621371
        if self.wind == "m/s":
            return kmh / 3.6
        return kmh

    def wind_text(self, kmh: float) -> str:
        v = self.wind_value(kmh)
        return f"{v:.1f} {self.wind}" if self.wind == "m/s" else f"{v:.0f} {self.wind}"

    # ---- pressure
    def pressure_value(self, hpa: float) -> float:
        if self.pressure == "inHg":
            return hpa * 0.02953
        if self.pressure == "mmHg":
            return hpa * 0.750062
        return hpa

    def pressure_text(self, hpa: float) -> str:
        v = self.pressure_value(hpa)
        return f"{v:.2f} {self.pressure}" if self.pressure == "inHg" else f"{v:.0f} {self.pressure}"

    # ---- distance (follows the wind-unit family)
    def distance_text(self, km: float) -> str:
        if self.wind == "mph":
            return f"{km * 0.621371:.1f} mi"
        return f"{km:.1f} km"

    def precip_text(self, mm: float) -> str:
        if self.wind == "mph":
            return f"{mm * 0.03937:.2f} in"
        return f"{mm:.1f} mm"
