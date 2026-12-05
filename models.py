"""Domain models for AtmoScope weather data, location, and settings."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from typing import Any


@dataclass
class Location:
    """Represents a geographic location for weather queries."""

    name: str
    country: str
    latitude: float
    longitude: float
    timezone: str = "auto"
    region: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Location:
        return cls(
            name=str(data["name"]),
            country=str(data.get("country", "")),
            latitude=float(data["latitude"]),
            longitude=float(data["longitude"]),
            timezone=str(data.get("timezone", "auto")),
            region=str(data.get("region", "")),
        )


@dataclass
class CurrentWeather:
    """Current weather conditions and atmospheric details."""

    temperature_c: float
    apparent_temperature_c: float
    weather_code: int
    condition: str
    icon_key: str
    is_day: bool
    humidity: int
    wind_speed_kmh: float
    uv_index: float | None
    uv_label: str
    precipitation_probability: float | None
    sunrise: str
    sunset: str
    visibility_km: float | None
    updated_at: str
    precipitation_end: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CurrentWeather:
        return cls(
            temperature_c=float(data["temperature_c"]),
            apparent_temperature_c=float(data["apparent_temperature_c"]),
            weather_code=int(data["weather_code"]),
            condition=str(data["condition"]),
            icon_key=str(data["icon_key"]),
            is_day=bool(data.get("is_day", True)),
            humidity=int(data["humidity"]),
            wind_speed_kmh=float(data["wind_speed_kmh"]),
            uv_index=data.get("uv_index"),
            uv_label=str(data["uv_label"]),
            precipitation_probability=data.get("precipitation_probability") if data.get("precipitation_end") else None,
            precipitation_end=data.get("precipitation_end"),
            sunrise=str(data["sunrise"]),
            sunset=str(data["sunset"]),
            visibility_km=data.get("visibility_km"),
            updated_at=str(data["updated_at"]),
        )


@dataclass
class HourlyForecastItem:
    """Single hourly forecast entry."""

    time_iso: str
    hour_label: str
    temperature_c: float
    weather_code: int
    condition: str
    icon_key: str
    is_day: bool = True
    precipitation_probability: float | None = None
    uv_index: float | None = None
    wind_speed_kmh: float | None = None
    humidity: float | None = None
    apparent_temperature_c: float | None = None
    dew_point_c: float | None = None
    precipitation_mm: float | None = None
    rain_mm: float | None = None
    showers_mm: float | None = None
    snowfall_cm: float | None = None
    wind_gusts_kmh: float | None = None
    wind_direction_deg: float | None = None
    cloud_cover: float | None = None
    visibility_m: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> HourlyForecastItem:
        return cls(
            time_iso=str(data["time_iso"]),
            hour_label=str(data["hour_label"]),
            temperature_c=float(data["temperature_c"]),
            weather_code=int(data["weather_code"]),
            condition=str(data["condition"]),
            icon_key=str(data["icon_key"]),
            is_day=bool(data.get("is_day", True)),
            **{entry.name: data.get(entry.name) for entry in fields(cls) if entry.default is None},
        )


@dataclass
class DailyForecastItem:
    """Single daily forecast entry."""

    date_iso: str
    day_label: str
    temp_max_c: float
    temp_min_c: float
    weather_code: int
    condition: str
    icon_key: str
    precipitation_probability_max: float | None = None
    uv_index_max: float | None = None
    wind_speed_max_kmh: float | None = None
    humidity_mean: float | None = None
    apparent_temperature_max_c: float | None = None
    apparent_temperature_min_c: float | None = None
    precipitation_sum_mm: float | None = None
    rain_sum_mm: float | None = None
    showers_sum_mm: float | None = None
    snowfall_sum_cm: float | None = None
    wind_gusts_max_kmh: float | None = None
    wind_direction_dominant_deg: float | None = None
    sunrise_iso: str | None = None
    sunset_iso: str | None = None
    daylight_duration_s: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DailyForecastItem:
        return cls(
            date_iso=str(data["date_iso"]),
            day_label=str(data["day_label"]),
            temp_max_c=float(data["temp_max_c"]),
            temp_min_c=float(data["temp_min_c"]),
            weather_code=int(data["weather_code"]),
            condition=str(data["condition"]),
            icon_key=str(data["icon_key"]),
            **{entry.name: data.get(entry.name) for entry in fields(cls) if entry.default is None},
        )


ForecastItem = HourlyForecastItem | DailyForecastItem


@dataclass
class WeatherData:
    """Complete weather snapshot persisted to local JSON."""

    location: Location
    current: CurrentWeather
    hourly: list[HourlyForecastItem] = field(default_factory=list)
    daily: list[DailyForecastItem] = field(default_factory=list)
    fetched_at_iso: str = ""
    current_hour_index: int = 0

    @property
    def remaining_today(self) -> list[HourlyForecastItem]:
        """Slots after the current one on the same local forecast date."""
        if not 0 <= self.current_hour_index < len(self.hourly):
            return []
        local_date = self.hourly[self.current_hour_index].time_iso[:10]
        return [
            hour
            for hour in self.hourly[self.current_hour_index + 1 :]
            if hour.time_iso[:10] == local_date
        ]

    def to_dict(self) -> dict[str, Any]:
        return {
            "location": self.location.to_dict(),
            "current": self.current.to_dict(),
            "hourly": [item.to_dict() for item in self.hourly],
            "daily": [item.to_dict() for item in self.daily],
            "fetched_at_iso": self.fetched_at_iso,
            "current_hour_index": self.current_hour_index,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> WeatherData:
        return cls(
            location=Location.from_dict(data["location"]),
            current=CurrentWeather.from_dict(data["current"]),
            hourly=[HourlyForecastItem.from_dict(x) for x in data.get("hourly", [])],
            daily=[DailyForecastItem.from_dict(x) for x in data.get("daily", [])],
            fetched_at_iso=str(data.get("fetched_at_iso", "")),
            current_hour_index=int(data.get("current_hour_index", 0)),
        )


@dataclass
class AppSettings:
    """User preferences persisted across launches."""

    appearance: str = "system"  # "light" | "dark" | "system"
    unit: str = "C"  # "C" | "F"
    recent_locations: list[Location] = field(default_factory=list)

    def remember_location(self, location: Location) -> None:
        coordinates = (location.latitude, location.longitude)
        self.recent_locations = [location] + [
            recent for recent in self.recent_locations
            if (recent.latitude, recent.longitude) != coordinates
        ][:4]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AppSettings:
        appearance = str(data.get("appearance", "system")).lower()
        if appearance not in {"light", "dark", "system"}:
            appearance = "system"
        unit = str(data.get("unit", "C")).upper()
        if unit not in {"C", "F"}:
            unit = "C"
        settings = cls(appearance=appearance, unit=unit)
        recents = data.get("recent_locations")
        if isinstance(recents, list):
            for entry in reversed(recents):
                if isinstance(entry, dict):
                    try:
                        settings.remember_location(Location.from_dict(entry))
                    except (KeyError, TypeError, ValueError):
                        continue
        return settings
