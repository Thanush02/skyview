"""Plain data models for locations and weather."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import List, Optional


@dataclass(frozen=True)
class Location:
    name: str
    country: str
    latitude: float
    longitude: float
    admin1: str = ""
    timezone: str = ""

    @property
    def label(self) -> str:
        """'Chennai, Tamil Nadu, India' (parts that are empty are skipped)."""
        parts = [self.name]
        if self.admin1 and self.admin1 != self.name:
            parts.append(self.admin1)
        if self.country:
            parts.append(self.country)
        return ", ".join(parts)

    @property
    def short_label(self) -> str:
        return f"{self.name}, {self.country}" if self.country else self.name

    @property
    def key(self) -> str:
        return f"{self.latitude:.2f},{self.longitude:.2f}"

    def to_dict(self) -> dict:
        return {
            "name": self.name, "country": self.country, "admin1": self.admin1,
            "latitude": self.latitude, "longitude": self.longitude,
            "timezone": self.timezone,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Location":
        return cls(
            name=d.get("name", ""), country=d.get("country", ""),
            latitude=float(d["latitude"]), longitude=float(d["longitude"]),
            admin1=d.get("admin1", "") or "", timezone=d.get("timezone", "") or "",
        )


@dataclass
class CurrentWeather:
    temperature: float
    feels_like: float
    humidity: float
    wind_speed: float          # km/h
    wind_direction: float      # degrees
    wind_gusts: float          # km/h
    pressure: float            # hPa
    cloud_cover: float         # %
    precipitation: float       # mm
    weather_code: int
    is_day: bool
    visibility_km: float
    uv_index: float
    dew_point: float


@dataclass
class HourlyForecast:
    time: datetime             # naive, local time of the location
    temperature: float
    feels_like: float
    precipitation_probability: float
    precipitation: float
    weather_code: int
    wind_speed: float
    humidity: float
    is_day: bool


@dataclass
class DailyForecast:
    date: date
    weather_code: int
    temp_max: float
    temp_min: float
    sunrise: Optional[datetime]
    sunset: Optional[datetime]
    uv_index_max: float
    precipitation_probability: float
    precipitation_sum: float
    wind_speed_max: float


@dataclass
class AirQuality:
    us_aqi: float
    pm2_5: float
    pm10: float
    ozone: float
    no2: float

    _BANDS = (
        (50, "Good", "#22C55E"),
        (100, "Moderate", "#EAB308"),
        (150, "Unhealthy for sensitive groups", "#F97316"),
        (200, "Unhealthy", "#EF4444"),
        (300, "Very unhealthy", "#A855F7"),
        (10_000, "Hazardous", "#9F1239"),
    )

    @property
    def category(self) -> str:
        for limit, name, _ in self._BANDS:
            if self.us_aqi <= limit:
                return name
        return "Hazardous"

    @property
    def color(self) -> str:
        for limit, _, col in self._BANDS:
            if self.us_aqi <= limit:
                return col
        return "#9F1239"


@dataclass
class WeatherData:
    location: Location
    current: CurrentWeather
    hourly: List[HourlyForecast]
    daily: List[DailyForecast]
    air_quality: Optional[AirQuality]
    utc_offset_seconds: int
    fetched_at: datetime                      # aware, UTC
    offline: bool = False                     # True when served from the cache after a network failure
    extra: dict = field(default_factory=dict)

    # ---- convenience accessors (keep the names used throughout the UI)
    @property
    def city(self) -> str:
        return self.location.name

    @property
    def country(self) -> str:
        return self.location.country

    @property
    def latitude(self) -> float:
        return self.location.latitude

    @property
    def longitude(self) -> float:
        return self.location.longitude

    @property
    def local_now(self) -> datetime:
        """Current wall-clock time at the location (naive)."""
        utc = datetime.now(timezone.utc)
        return (utc + timedelta(seconds=self.utc_offset_seconds)).replace(tzinfo=None)

    @property
    def fetched_local(self) -> datetime:
        return (self.fetched_at + timedelta(seconds=self.utc_offset_seconds)).replace(tzinfo=None)

    @property
    def today(self) -> Optional[DailyForecast]:
        return self.daily[0] if self.daily else None

    def next_hours(self, n: int = 24) -> List[HourlyForecast]:
        """The next `n` hourly entries starting with the current hour."""
        now_hour = self.local_now.replace(minute=0, second=0, microsecond=0)
        start = 0
        for i, h in enumerate(self.hourly):
            if h.time >= now_hour:
                start = i
                break
        else:
            start = max(0, len(self.hourly) - n)
        return self.hourly[start:start + n]
