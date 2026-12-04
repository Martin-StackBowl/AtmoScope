"""Full forecast for a selected hour or local calendar day."""

from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timedelta
from typing import Awaitable, Callable

import flet as ft

from models import DailyForecastItem, ForecastItem, HourlyForecastItem, WeatherData
from services.storage import format_temp
from services.weather_api import uv_category
from ui.theme import ThemePalette
from ui.widgets import segmented_control, weather_icon


def _number(value: float | None, unit: str, decimals: int = 0) -> str:
    if value is None:
        return "Unavailable"
    return f"{value:.{decimals}f}{unit}"


def _temperature(value: float | None, unit: str) -> str:
    return format_temp(value, unit) if value is not None else "Unavailable"


def _time(timestamp: str | None) -> str:
    return timestamp[11:16] if timestamp else "Unavailable"


def _hour_range(end: datetime) -> str:
    start = end - timedelta(hours=1)
    return f"{start:%H:%M}–{end:%H:%M}"


def _direction(degrees: float | None) -> str:
    if degrees is None:
        return "Unavailable"
    directions = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
    return directions[int((degrees + 22.5) // 45) % len(directions)]


def _uv(value: float | None) -> str:
    return f"{value:g} · {uv_category(value)}" if value is not None else "Unavailable"


def _visibility(metres: float | None) -> str:
    if metres is not None and metres >= 1000:
        return _number(metres / 1000, " km", 1)
    return _number(metres, " m")


def _duration(seconds: float | None) -> str:
    if seconds is None:
        return "Unavailable"
    hours, minutes = divmod(round(seconds / 60), 60)
    return f"{hours} h {minutes:02d} min"


def _peak_hour(
    hours: list[HourlyForecastItem], read: Callable[[HourlyForecastItem], float | None]
) -> HourlyForecastItem | None:
    readings = [(value, hour) for hour in hours if (value := read(hour)) is not None and value > 0]
    return max(readings, key=lambda pair: pair[0], default=(0, None))[1]


def _precipitation_types(
    rain: float | None, showers: float | None, snow: float | None
) -> list[tuple[str, str]]:
    return [
        (label, _number(value, unit, 1))
        for label, value, unit in (
            ("Rain", rain, " mm"),
            ("Showers", showers, " mm"),
            ("Snowfall", snow, " cm"),
        )
        if value is not None and value > 0
    ]


def _storm_period(hours: list[HourlyForecastItem]) -> str | None:
    storms = [_time(hour.time_iso) for hour in hours if hour.weather_code >= 95]
    if not storms:
        return None
    return ", ".join(storms)


def _day_parts(
    hours: list[HourlyForecastItem], unit: str
) -> list[tuple[str, str]]:
    summaries = []
    for label, start, end in (
        ("Overnight", 0, 6),
        ("Morning", 6, 12),
        ("Afternoon", 12, 18),
        ("Evening", 18, 24),
    ):
        period = [hour for hour in hours if start <= int(hour.time_iso[11:13]) < end]
        if period:
            condition = Counter(hour.condition for hour in period).most_common(1)[0][0]
            low = format_temp(min(hour.temperature_c for hour in period), unit)
            high = format_temp(max(hour.temperature_c for hour in period), unit)
            temperature = f"{low}–{high}" if low != high else low
            summaries.append((label, f"{condition} · {temperature}"))
    return summaries


def build_forecast_details_view(
    *,
    weather: WeatherData,
    item: ForecastItem,
    palette: ThemePalette,
    unit: str,
    on_back: Callable[[], None],
    on_refresh: Callable[[], Awaitable[None]],
    cached_period: bool = False,
) -> ft.RefreshIndicator:
    def secondary(value: str, size: int = 13) -> ft.Text:
        return ft.Text(value, size=size, color=palette.text_secondary)

    def heading(value: str, size: int = 17) -> ft.Text:
        return ft.Text(value, size=size, weight=ft.FontWeight.BOLD, color=palette.text_primary)

    def surface(*controls: ft.Control) -> ft.Container:
        return ft.Container(
            bgcolor=palette.card_bg,
            border=ft.Border.all(1, palette.card_border),
            border_radius=22,
            padding=16,
            content=ft.Column(spacing=12, controls=list(controls)),
        )

    def section(
        title: str, metrics: list[tuple[str, str]], note: str | None = None
    ) -> ft.Container:
        controls: list[ft.Control] = [heading(title)]
        if note:
            controls.append(secondary(note))
        for label, value in metrics:
            controls.append(
                ft.Row(
                    vertical_alignment=ft.CrossAxisAlignment.START,
                    controls=[
                        ft.Container(
                            expand=True,
                            content=ft.Text(
                                label,
                                size=13,
                                weight=ft.FontWeight.W_500,
                                color=palette.text_secondary,
                            ),
                        ),
                        ft.Container(
                            expand=True,
                            content=ft.Text(
                                value,
                                text_align=ft.TextAlign.RIGHT,
                                size=13,
                                weight=ft.FontWeight.W_600,
                                color=palette.text_primary,
                            ),
                        ),
                    ],
                )
            )
        return surface(*controls)

    def timeline(
        title: str, hours: list[HourlyForecastItem], selected: str | None = None
    ) -> ft.Container:
        if not hours:
            return surface(heading(title), secondary("No hourly entries for this period."))
        modes = [("weather", "Rain"), ("wind", "Wind"), ("comfort", "Comfort"), ("sky", "Sky")]
        detail = ft.Container()

        temperature_unit = f"°{unit}"
        metrics = {
            "weather": [
                ("Chance", "%", lambda h: _number(h.precipitation_probability, "")),
                ("Amount", "mm", lambda h: _number(h.precipitation_mm, "", 1)),
            ],
            "wind": [
                ("Wind speed", "km/h", lambda h: _number(h.wind_speed_kmh, "")),
                ("Peak gust", "km/h", lambda h: _number(h.wind_gusts_kmh, "")),
                ("Direction", "", lambda h: _direction(h.wind_direction_deg)),
            ],
            "comfort": [
                ("Feels like", temperature_unit, lambda h: _temperature(h.apparent_temperature_c, unit).removesuffix("°")),
                ("Humidity", "%", lambda h: _number(h.humidity, "")),
                ("Dew point", temperature_unit, lambda h: _temperature(h.dew_point_c, unit).removesuffix("°")),
            ],
            "sky": [
                ("Cloud cover", "%", lambda h: _number(h.cloud_cover, "")),
                ("Visibility", "km", lambda h: _number(h.visibility_m / 1000, "", 1)
                 if h.visibility_m is not None else "Unavailable"),
                ("UV index", "", lambda h: _number(h.uv_index, "", 1)),
            ],
        }

        def metric_cell(content: ft.Control, *, pinned: bool = False) -> ft.Container:
            return ft.Container(
                content=content,
                height=48,
                alignment=ft.Alignment.CENTER_LEFT if pinned else ft.Alignment.CENTER,
                padding=ft.Padding.symmetric(horizontal=8),
                border=ft.Border.only(top=ft.BorderSide(1, palette.divider)),
            )

        def label(text: str) -> ft.Text:
            return ft.Text(text, size=13, weight=ft.FontWeight.W_500, color=palette.text_secondary)

        def render_hours(mode: str) -> None:
            rows = metrics[mode]
            header_height = 98
            hour_width = 66
            pinned_cells = [
                ft.Container(height=header_height, padding=8, content=ft.Column(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[label("Hour"), label(f"Temp. {temperature_unit}")],
                )),
            ]
            for name, symbol, _ in rows:
                lines = [label(name)]
                if symbol:
                    lines.append(secondary(symbol, 12))
                pinned_cells.append(metric_cell(ft.Column(
                    tight=True, spacing=0, controls=lines,
                ), pinned=True))

            columns = []
            for hour in hours:
                time = _time(hour.time_iso)
                if selected and hour.time_iso[:10] != selected[:10]:
                    time = f"{date.fromisoformat(hour.time_iso[:10]):%a} {time}"
                temperature = format_temp(hour.temperature_c, unit)
                cells = [ft.Container(
                    height=header_height, width=hour_width,
                    alignment=ft.Alignment.CENTER,
                    padding=ft.Padding.symmetric(vertical=8),
                    content=ft.Column(
                        spacing=0,
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            heading(time, 13),
                            ft.Container(width=30, height=30, alignment=ft.Alignment.CENTER,
                                         content=weather_icon(hour.icon_key, palette, size=26)),
                            heading(temperature, 16),
                        ],
                    ),
                )]
                description = [time, hour.condition, f"Temperature {temperature}{unit}"]
                for name, symbol, read in rows:
                    value = read(hour)
                    available = value != "Unavailable"
                    cells.append(metric_cell(heading(value if available else "—", 14)))
                    description.append(f"{name} {value} {symbol if available else ''}".strip())

                is_selected = hour.time_iso == selected
                columns.append(ft.Semantics(
                    label=", ".join(description), selected=is_selected,
                    exclude_semantics=True, container=True,
                    content=ft.Container(
                        width=hour_width, bgcolor=palette.header_button_bg if is_selected else None,
                        content=ft.Column(spacing=0, controls=cells),
                    ),
                ))

            table = ft.Container(
                bgcolor=palette.bg_top, border_radius=14,
                border=ft.Border.all(1, palette.card_border),
                clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                content=ft.Row(spacing=0, controls=[
                    ft.Container(
                        width=90, bgcolor=palette.card_bg,
                        border=ft.Border.only(right=ft.BorderSide(1, palette.divider)),
                        content=ft.Column(spacing=0, controls=pinned_cells),
                    ),
                    ft.Row(expand=True, spacing=0, scroll=ft.ScrollMode.AUTO, controls=columns),
                ]),
            )
            detail.content = ft.Column(spacing=8, controls=[
                segmented_control(options=modes, selected_value=mode, on_select=change_mode,
                                  palette=palette, height=36),
                table,
            ])

        def change_mode(mode: str) -> None:
            render_hours(mode)
            detail.update()

        render_hours("weather")
        return surface(heading(title), detail)

    def overview(title: str, subline: str, item: ForecastItem) -> ft.Container:
        if isinstance(item, HourlyForecastItem):
            temperature = heading(format_temp(item.temperature_c, unit), 32)
        else:
            temperature = ft.Row(
                spacing=18,
                controls=[
                    ft.Column(
                        spacing=0,
                        controls=[heading(format_temp(value, unit), 28), secondary(label, 12)],
                    )
                    for value, label in [(item.temp_max_c, "High"), (item.temp_min_c, "Low")]
                ],
            )
        return ft.Container(
            bgcolor=palette.hero_card_bottom,
            border=ft.Border.all(1, palette.card_border),
            border_radius=22,
            padding=18,
            content=ft.Column(
                spacing=8,
                controls=[
                    heading(title, 20),
                    ft.Row(
                        controls=[
                            ft.Column(
                                expand=True,
                                spacing=4,
                                controls=[temperature, heading(item.condition, 16), secondary(subline)],
                            ),
                            ft.Container(
                                width=54,
                                height=54,
                                alignment=ft.Alignment.CENTER,
                                content=weather_icon(item.icon_key, palette, size=44),
                            ),
                        ],
                    ),
                ],
            ),
        )

    top_bar = ft.Row(
        spacing=10,
        controls=[
            ft.IconButton(
                icon=ft.Icons.ARROW_BACK_ROUNDED,
                icon_color=palette.text_primary,
                bgcolor=palette.header_button_bg,
                width=44,
                height=44,
                tooltip="Back to forecast",
                on_click=lambda _: on_back(),
            ),
            ft.Column(
                expand=True,
                spacing=2,
                controls=[heading("Full forecast", 20), secondary(weather.location.name)],
            ),
        ],
    )
    controls: list[ft.Control] = [top_bar]
    if cached_period:
        controls.append(secondary("Showing the last saved forecast for this period."))

    if isinstance(item, HourlyForecastItem):
        if item.apparent_temperature_c is None and item.precipitation_mm is None:
            controls.append(secondary("Refresh the forecast to load any missing details."))
        moment = datetime.fromisoformat(item.time_iso)
        time = _time(item.time_iso)
        idx = next(
            (i for i, hour in enumerate(weather.hourly) if hour.time_iso == item.time_iso),
            None,
        )
        nearby = weather.hourly[max(0, idx - 2) : idx + 4] if idx is not None else [item]
        day = next((day for day in weather.daily if day.date_iso == item.time_iso[:10]), None)
        precipitation = [
            ("Precipitation chance", _number(item.precipitation_probability, "%")),
            ("Expected amount", _number(item.precipitation_mm, " mm", 1)),
            *_precipitation_types(item.rain_mm, item.showers_mm, item.snowfall_cm),
        ]
        if item.weather_code >= 95:
            precipitation.append(("Thunderstorms", "Forecast for this hour"))
        sun = [("UV index", _uv(item.uv_index)), ("Sky", "Daylight" if item.is_day else "Dark")]
        if day and (day.sunrise_iso or day.sunset_iso):
            sun.extend([("Sunrise", _time(day.sunrise_iso)), ("Sunset", _time(day.sunset_iso))])

        controls.extend(
            [
                overview(
                    f"{moment:%A} {moment.day} {moment:%B} · {time}",
                    f"Feels like {_temperature(item.apparent_temperature_c, unit)}"
                    if item.apparent_temperature_c is not None
                    else "Feels like unavailable",
                    item,
                ),
                timeline("Around this hour", nearby, item.time_iso),
                section("Precipitation", precipitation, f"Hour ending at {time}"),
                section(
                    "Wind",
                    [
                        ("Wind speed", _number(item.wind_speed_kmh, " km/h")),
                        (f"Peak gust · {_hour_range(moment)}", _number(item.wind_gusts_kmh, " km/h")),
                        ("Direction", _direction(item.wind_direction_deg)),
                    ],
                ),
                section(
                    "Air and visibility",
                    [
                        ("Cloud cover", _number(item.cloud_cover, "%")),
                        ("Humidity", _number(item.humidity, "%")),
                        ("Dew point", _temperature(item.dew_point_c, unit)),
                        ("Visibility", _visibility(item.visibility_m)),
                    ],
                ),
                section("Sun and UV", sun),
            ]
        )
    else:
        controls.extend(_daily_sections(weather, item, unit, overview, timeline, section))

    controls.append(
        ft.Container(alignment=ft.Alignment.CENTER, content=secondary("Powered by Open-Meteo", 12))
    )
    return ft.RefreshIndicator(
        expand=True,
        color=palette.accent,
        bgcolor=palette.card_bg,
        on_refresh=on_refresh,
        content=ft.ListView(expand=True, spacing=14, padding=16, controls=controls),
    )


def _daily_sections(
    weather: WeatherData,
    item: DailyForecastItem,
    unit: str,
    overview: Callable[[str, str, ForecastItem], ft.Container],
    timeline: Callable[[str, list[HourlyForecastItem]], ft.Container],
    section: Callable[[str, list[tuple[str, str]]], ft.Container],
) -> list[ft.Control]:
    day = date.fromisoformat(item.date_iso)
    tomorrow = (day + timedelta(days=1)).isoformat()
    daily_hours = [hour for hour in weather.hourly if hour.time_iso[:10] == item.date_iso]
    today = item.day_label == "Today"
    available_hours = weather.hourly[weather.current_hour_index + 1 :] if today else weather.hourly
    outlook = [hour for hour in available_hours if hour.time_iso[:10] == item.date_iso]
    # Midnight ends the previous day for hourly precipitation and gusts.
    end_hours = [
        hour for hour in weather.hourly if f"{item.date_iso}T00:00" < hour.time_iso <= f"{tomorrow}T00:00"
    ]
    rain_hours = [
        hour for hour in available_hours
        if f"{item.date_iso}T00:00" < hour.time_iso <= f"{tomorrow}T00:00"
    ]
    peak_rain = _peak_hour(rain_hours, lambda hour: hour.precipitation_probability)
    wettest = _peak_hour(rain_hours, lambda hour: hour.precipitation_mm)
    peak_gust = _peak_hour(end_hours, lambda hour: hour.wind_gusts_kmh)
    peak_uv = _peak_hour(daily_hours, lambda hour: hour.uv_index)
    low_vis = min(
        (hour for hour in outlook if hour.visibility_m is not None and hour.visibility_m < 5000),
        key=lambda hour: hour.visibility_m,
        default=None,
    )
    feels_like = (
        f"Feels like {_temperature(item.apparent_temperature_min_c, unit)} to "
        f"{_temperature(item.apparent_temperature_max_c, unit)}"
        if item.apparent_temperature_min_c is not None and item.apparent_temperature_max_c is not None
        else "Feels-like range unavailable"
    )
    title = f"Today · {day.day} {day:%B}" if today else f"{day:%A} {day.day} {day:%B}"
    panels = [overview(title, feels_like, item)]
    by_part = _day_parts(outlook, unit)
    if by_part:
        panels.append(section("By time of day", by_part))
    panels.append(timeline("Rest of today" if today else "Hourly outlook", outlook))

    precipitation = [
        ("Peak hourly chance", _number(item.precipitation_probability_max, "%")),
        ("Day’s expected total", _number(item.precipitation_sum_mm, " mm", 1)),
        *_precipitation_types(item.rain_sum_mm, item.showers_sum_mm, item.snowfall_sum_cm),
    ]
    if peak_rain:
        precipitation.append((
            "Highest remaining chance" if today else "Highest chance",
            f"{_number(peak_rain.precipitation_probability, '%')} · hour to {_time(peak_rain.time_iso)}",
        ))
    if wettest:
        precipitation.append((
            "Wettest remaining hour" if today else "Wettest hour",
            f"{_number(wettest.precipitation_mm, ' mm', 1)} · hour to {_time(wettest.time_iso)}",
        ))
    if storms := _storm_period(rain_hours):
        precipitation.append(("Thunderstorms · hours ending", storms))

    wind = [
        ("Maximum wind speed", _number(item.wind_speed_max_kmh, " km/h")),
        ("Peak gust", _number(item.wind_gusts_max_kmh, " km/h")),
        ("Prevailing direction", _direction(item.wind_direction_dominant_deg)),
    ]
    if peak_gust and peak_gust.wind_gusts_kmh == item.wind_gusts_max_kmh:
        wind.append(("Peak gust · hour ending", _time(peak_gust.time_iso)))

    sunlight = [
        ("Sunrise", _time(item.sunrise_iso)),
        ("Sunset", _time(item.sunset_iso)),
        ("Daylight", _duration(item.daylight_duration_s)),
        ("Peak UV index", _uv(item.uv_index_max)),
    ]
    if peak_uv and peak_uv.uv_index == item.uv_index_max:
        sunlight.append(("Peak UV time", _time(peak_uv.time_iso)))

    comfort = [("Average humidity", _number(item.humidity_mean, "%"))]
    if len(daily_hours) >= 23:
        warmest = max(daily_hours, key=lambda hour: hour.temperature_c)
        coolest = min(daily_hours, key=lambda hour: hour.temperature_c)
        comfort.extend([
            ("Warmest hour", f"{format_temp(warmest.temperature_c, unit)} at {_time(warmest.time_iso)}"),
            ("Coolest hour", f"{format_temp(coolest.temperature_c, unit)} at {_time(coolest.time_iso)}"),
        ])
    clouds = [hour.cloud_cover for hour in outlook if hour.cloud_cover is not None]
    if clouds:
        comfort.append(("Cloud cover range", f"{min(clouds):.0f}–{max(clouds):.0f}%"))
    if low_vis:
        comfort.append(("Reduced visibility", f"{_visibility(low_vis.visibility_m)} at {_time(low_vis.time_iso)}"))

    panels.extend([
        section("Precipitation and storms", precipitation),
        section("Wind", wind),
        section("Sun and UV", sunlight),
        section("Comfort and sky", comfort),
    ])
    return panels
