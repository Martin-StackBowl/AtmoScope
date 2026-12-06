"""Full forecast for a selected hour or local calendar day."""

from __future__ import annotations

from collections import Counter
from datetime import date
from typing import Awaitable, Callable

import flet as ft

from models import DailyForecastItem, ForecastItem, HourlyForecastItem, WeatherData
from services.storage import format_temp
from services.weather_api import THUNDERSTORM_CODES, daily_condition, uv_category, wmo_to_info
from ui.theme import ThemePalette
from ui.widgets import segmented_control, weather_hero_card, weather_icon


def _number(value: float | None, unit: str, decimals: int = 0) -> str:
    if value is None:
        return "Unavailable"
    return f"{value:.{decimals}f}{unit}"


def _temperature(value: float | None, unit: str) -> str:
    return format_temp(value, unit) if value is not None else "Unavailable"


def _time(timestamp: str | None) -> str:
    return timestamp[11:16] if timestamp else "Unavailable"


def _amount(value: float | None, unit: str = "") -> str:
    if value is not None and 0 < value < 0.1:
        return f"<0.1{unit}"
    return _number(value, unit, 1)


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
        (label, _amount(value, unit))
        for label, value, unit in (
            ("Rain", rain, " mm"),
            ("Showers", showers, " mm"),
            ("Snowfall", snow, " cm"),
        )
        if value is not None and value > 0
    ]


def _day_parts(
    weather: WeatherData,
    hours: list[HourlyForecastItem],
    interval_hours: list[HourlyForecastItem],
    unit: str,
) -> list[tuple[str, str]]:
    summaries = []
    for label, start, end in (
        ("Overnight", 0, 6),
        ("Morning", 6, 12),
        ("Afternoon", 12, 18),
        ("Evening", 18, 24),
    ):
        period = [hour for hour in hours if start <= weather.forecast_time(hour.time_iso).hour < end]
        conditions = [hour for hour in period if 0 <= hour.weather_code < 51]
        conditions += [hour for hour in interval_hours if hour.weather_code >= 51
                       and start <= weather.hour_start(hour.time_iso).hour < end]
        if not period and not conditions:
            continue
        names = Counter(wmo_to_info(hour.weather_code, hour.is_day)[0] for hour in conditions)
        condition = names.most_common(1)[0][0] if names else "Conditions unavailable"
        # Mention a short severe event even when it is not the prevailing condition.
        priority = (99, 97, 96, 95, 67, 66, 57, 56, 86, 75, 82, 65)
        event = min((hour for hour in conditions if hour.weather_code in priority),
                    key=lambda hour: priority.index(hour.weather_code), default=None)
        if event:
            event_name = wmo_to_info(event.weather_code, event.is_day)[0]
            if event_name != condition:
                condition += f" · {event_name.lower()} {weather.hour_window(event.time_iso)}"
        if period:
            low = format_temp(min(hour.temperature_c for hour in period), unit)
            high = format_temp(max(hour.temperature_c for hour in period), unit)
            temperature = f"{low}–{high}" if low != high else low
            condition += f" · {temperature}"
        summaries.append((label, condition))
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
) -> ft.Control:
    def secondary(value: str, size: int = 13) -> ft.Text:
        return ft.Text(value, size=size, color=palette.text_secondary)

    def heading(value: str, size: int = 17) -> ft.Text:
        return ft.Text(value, size=size, weight=ft.FontWeight.BOLD, color=palette.text_primary)

    def surface(*controls: ft.Control, padding: int | ft.Padding = 16) -> ft.Container:
        return ft.Container(
            bgcolor=palette.card_bg,
            border=ft.Border.all(1, palette.card_border),
            border_radius=22,
            padding=padding,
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
        modes = [("weather", "Precip."), ("wind", "Wind"), ("comfort", "Comfort"), ("sky", "Sky")]
        detail = ft.Container()

        temperature_unit = f"°{unit}"
        metrics = {
            "weather": [
                ("Chance", "%", lambda h: _number(h.precipitation_probability, "")),
                ("Amount", "mm", lambda h: _amount(h.precipitation_mm)),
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

        def timeline_cell(
            content: ft.Control, *, pinned: bool = False, is_time: bool = False,
            background: str | None = None,
        ) -> ft.Container:
            return ft.Container(
                content=content,
                height=48,
                alignment=ft.Alignment.CENTER_LEFT if pinned else ft.Alignment.CENTER,
                padding=ft.Padding.only(left=16, right=8) if pinned else None,
                bgcolor=background,
                border=None if is_time else ft.Border.only(top=ft.BorderSide(1, palette.divider)),
            )

        def label(text: str) -> ft.Text:
            return ft.Text(text, size=13, weight=ft.FontWeight.W_500, color=palette.text_secondary)

        def metric_label(name: str, symbol: str) -> ft.Container:
            lines = [label(name)]
            if symbol:
                lines.append(secondary(f"({symbol})", 12))
            return timeline_cell(ft.Column(
                tight=True, spacing=0, horizontal_alignment=ft.CrossAxisAlignment.START,
                controls=lines,
            ), pinned=True)

        def render_hours(mode: str) -> None:
            rows = metrics[mode]
            hour_width = 66
            pinned_cells = [
                timeline_cell(heading("Time", 13), pinned=True, is_time=True),
                timeline_cell(label("Condition"), pinned=True),
                metric_label("Temp.", temperature_unit),
                *(metric_label(name, symbol) for name, symbol, _ in rows),
            ]

            columns = []
            for hour in hours:
                moment = weather.forecast_time(hour.time_iso)
                time = weather.clock_label(hour.time_iso)
                if selected and moment.date() != weather.forecast_time(selected).date():
                    time = f"{moment:%a} {time}"
                temperature = format_temp(hour.temperature_c, unit)
                is_selected = hour.time_iso == selected
                cells = [
                    timeline_cell(
                        heading(time, 13), is_time=True,
                        background=None if is_selected else palette.card_bg,
                    ),
                    timeline_cell(weather_icon(hour.icon_key, palette, size=26)),
                    timeline_cell(heading(temperature.removesuffix("°"), 16)),
                ]
                description = [time, wmo_to_info(hour.weather_code, hour.is_day)[0], f"Temperature {temperature}{unit}"]
                if hour.weather_code >= 51:
                    description.append(f"Condition {weather.hour_window(hour.time_iso)}")
                for name, symbol, read in rows:
                    value = read(hour)
                    available = value != "Unavailable"
                    cells.append(timeline_cell(heading(value if available else "—", 14)))
                    reading = f"{name} {value} {symbol if available else ''}".strip()
                    if name in ("Chance", "Amount", "Peak gust", "UV index"):
                        reading += f" from {weather.hour_window(hour.time_iso)}"
                    description.append(reading)

                columns.append(ft.Semantics(
                    label=", ".join(description), selected=is_selected,
                    exclude_semantics=True, container=True,
                    content=ft.Container(
                        width=hour_width, bgcolor=palette.header_button_bg if is_selected else None,
                        content=ft.Column(spacing=0, controls=cells),
                    ),
                ))

            edge = ft.BorderSide(1, palette.card_border)
            table = ft.Container(
                bgcolor=palette.bg_top,
                border=ft.Border.only(top=edge, bottom=edge),
                content=ft.Row(spacing=0, controls=[
                    ft.Container(
                        width=98, bgcolor=palette.card_bg,
                        border=ft.Border.only(right=ft.BorderSide(1, palette.divider)),
                        content=ft.Column(spacing=0, controls=pinned_cells),
                    ),
                    ft.Row(expand=True, spacing=0, scroll=ft.ScrollMode.AUTO, controls=columns),
                ]),
            )
            detail.content = ft.Column(spacing=8, controls=[
                ft.Container(
                    padding=ft.Padding.symmetric(horizontal=16),
                    content=segmented_control(options=modes, selected_value=mode, on_select=change_mode,
                                              palette=palette, height=36),
                ),
                table,
            ])

        def change_mode(mode: str) -> None:
            render_hours(mode)
            detail.update()

        render_hours("weather")
        return surface(
            ft.Container(padding=ft.Padding.symmetric(horizontal=16), content=heading(title)),
            detail,
            padding=ft.Padding.symmetric(vertical=16),
        )

    if isinstance(item, HourlyForecastItem):
        moment = weather.forecast_time(item.time_iso)
        time = weather.clock_label(item.time_iso)
        period_label = f"{moment:%A} {moment.day} {moment:%B} · {time}"
        temperature = format_temp(item.temperature_c, unit)
        low_temperature = None
        feels_like = f"Feels like {_temperature(item.apparent_temperature_c, unit)}"
    else:
        day = date.fromisoformat(item.date_iso)
        period_label = f"{day:%A} {day.day} {day:%B}"
        temperature = format_temp(item.temp_max_c, unit)
        low_temperature = format_temp(item.temp_min_c, unit)
        feels_like = (
            f"Feels like {_temperature(item.apparent_temperature_min_c, unit)} to "
            f"{_temperature(item.apparent_temperature_max_c, unit)}"
            if item.apparent_temperature_min_c is not None and item.apparent_temperature_max_c is not None
            else "Feels-like range unavailable"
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
            heading("Full forecast", 20),
        ],
    )
    controls: list[ft.Control] = [
        weather_hero_card(
            palette,
            icon_key=item.icon_key,
            temperature=temperature,
            low_temperature=low_temperature,
            condition=wmo_to_info(item.weather_code, item.is_day)[0] if isinstance(item, HourlyForecastItem) else daily_condition(item, weather),
            feels_like=feels_like,
            header=ft.Column(
                spacing=2,
                controls=[heading(weather.location.name, 24), secondary(period_label)],
            ),
        ),
    ]
    if cached_period:
        controls.append(secondary("Showing the last saved forecast for this period."))

    if isinstance(item, HourlyForecastItem):
        if item.apparent_temperature_c is None and item.precipitation_mm is None:
            controls.append(secondary("Refresh the forecast to load any missing details."))
        idx = next(
            (i for i, hour in enumerate(weather.hourly) if hour.time_iso == item.time_iso),
            None,
        )
        nearby = weather.hourly[max(0, idx - 2) : idx + 4] if idx is not None else [item]
        day = next((day for day in weather.daily if day.date_iso == moment.date().isoformat()), None)
        precipitation = [
            ("Precipitation chance", _number(item.precipitation_probability, "%")),
            ("Forecast amount (liquid equivalent)" if item.snowfall_cm else "Forecast amount", _amount(item.precipitation_mm, " mm")),
            *_precipitation_types(item.rain_mm, item.showers_mm, item.snowfall_cm),
        ]
        if item.weather_code in THUNDERSTORM_CODES:
            precipitation.append(("Thunderstorms", "Forecast for this hour"))
        sun = [(f"UV index · {weather.hour_window(item.time_iso)}", _uv(item.uv_index)), ("Sky", "Daylight" if item.is_day else "Dark")]
        if day and (day.sunrise_iso or day.sunset_iso):
            sun.extend([("Sunrise", _time(day.sunrise_iso)), ("Sunset", _time(day.sunset_iso))])

        controls.extend(
            [
                timeline("Around this hour", nearby, item.time_iso),
                section("Precipitation", precipitation, weather.hour_window(item.time_iso)),
                section(
                    "Wind",
                    [
                        ("Wind speed", _number(item.wind_speed_kmh, " km/h")),
                        (f"Peak gust · {weather.hour_window(item.time_iso)}", _number(item.wind_gusts_kmh, " km/h")),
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
        controls.extend(_daily_sections(weather, item, unit, timeline, section))

    controls.append(
        ft.Container(alignment=ft.Alignment.CENTER, content=secondary("Powered by Open-Meteo", 12))
    )
    return ft.Column(
        expand=True,
        spacing=0,
        controls=[
            ft.Container(
                padding=ft.Padding.only(left=16, right=16, top=16),
                bgcolor=palette.bg_top,
                content=top_bar,
            ),
            ft.RefreshIndicator(
                expand=True,
                color=palette.accent,
                bgcolor=palette.card_bg,
                on_refresh=on_refresh,
                content=ft.ListView(expand=True, spacing=14, padding=16, controls=controls),
            ),
        ],
    )


def _daily_sections(
    weather: WeatherData,
    item: DailyForecastItem,
    unit: str,
    timeline: Callable[[str, list[HourlyForecastItem]], ft.Container],
    section: Callable[[str, list[tuple[str, str]]], ft.Container],
) -> list[ft.Control]:
    day = date.fromisoformat(item.date_iso)
    now = weather.local_now
    daily_hours = weather.hours_on_date(day)
    today = day == now.date()
    outlook = weather.upcoming_hours(now) if today else daily_hours
    end_hours = weather.hours_on_date(day, by_interval=True)
    rain_hours = [hour for hour in end_hours if weather.forecast_time(hour.time_iso).timestamp() > now.timestamp()] if today else end_hours
    peak_rain = _peak_hour(rain_hours, lambda hour: hour.precipitation_probability)
    wettest = _peak_hour(rain_hours, lambda hour: hour.precipitation_mm)
    peak_gust = _peak_hour(end_hours, lambda hour: hour.wind_gusts_kmh)
    peak_uv = _peak_hour(end_hours, lambda hour: hour.uv_index)
    low_vis = min(
        (hour for hour in outlook if hour.visibility_m is not None and hour.visibility_m < 5000),
        key=lambda hour: hour.visibility_m,
        default=None,
    )
    panels: list[ft.Control] = []
    by_part = _day_parts(weather, outlook, rain_hours, unit)
    if by_part:
        panels.append(section("Rest of today by time" if today else "By time of day", by_part))
    panels.append(timeline("Rest of today" if today else "Hourly outlook", outlook))

    daily_peak = _number(item.precipitation_probability_max, "%")
    if not today and peak_rain and peak_rain.precipitation_probability == item.precipitation_probability_max:
        daily_peak += f" · {weather.hour_window(peak_rain.time_iso)}"
    total_label = "Day total (liquid equivalent)" if item.snowfall_sum_cm else "Day total"
    precipitation = [
        ("Day’s peak hourly chance", daily_peak),
        (total_label, _amount(item.precipitation_sum_mm, " mm")),
        *_precipitation_types(item.rain_sum_mm, item.showers_sum_mm, item.snowfall_sum_cm),
    ]
    panels.append(section("Day’s precipitation", precipitation))

    timing = []
    if today and rain_hours:
        probabilities = [hour.precipitation_probability for hour in rain_hours if hour.precipitation_probability is not None]
        timing.append((
            "Highest hourly chance",
            f"{_number(peak_rain.precipitation_probability, '%')} · {weather.hour_window(peak_rain.time_iso)}"
            if peak_rain else _number(max(probabilities, default=None), "%"),
        ))
    final_hour = rain_hours[-1] if today and rain_hours else None
    if (final_hour is not None and final_hour is not peak_rain
            and weather.forecast_time(final_hour.time_iso).date() != day):
        timing.append((
            f"Chance · {weather.hour_window(final_hour.time_iso)}",
            _number(final_hour.precipitation_probability, "%"),
        ))
    if wettest:
        timing.append((
            "Wettest hour",
            f"{_amount(wettest.precipitation_mm, ' mm')} · {weather.hour_window(wettest.time_iso)}",
        ))
    storms = [weather.hour_window(hour.time_iso) for hour in rain_hours if hour.weather_code in THUNDERSTORM_CODES]
    if storms:
        timing.append(("Thunderstorms", ", ".join(storms)))
    if timing:
        panels.append(section("Precipitation timing", timing))

    wind = [
        ("Maximum wind speed", _number(item.wind_speed_max_kmh, " km/h")),
        ("Peak gust", _number(item.wind_gusts_max_kmh, " km/h")),
        ("Prevailing direction", _direction(item.wind_direction_dominant_deg)),
    ]
    if peak_gust and peak_gust.wind_gusts_kmh == item.wind_gusts_max_kmh:
        wind.append(("Peak gust window", weather.hour_window(peak_gust.time_iso)))

    sunlight = [
        ("Sunrise", _time(item.sunrise_iso)),
        ("Sunset", _time(item.sunset_iso)),
        ("Daylight", _duration(item.daylight_duration_s)),
        ("Peak UV index", _uv(item.uv_index_max)),
    ]
    if peak_uv and peak_uv.uv_index == item.uv_index_max:
        sunlight.append(("Peak UV window", weather.hour_window(peak_uv.time_iso)))

    comfort = [("Average humidity", _number(item.humidity_mean, "%"))]
    if len(daily_hours) >= 23:
        warmest = max(daily_hours, key=lambda hour: hour.temperature_c)
        coolest = min(daily_hours, key=lambda hour: hour.temperature_c)
        comfort.extend([
            ("Warmest hourly reading", f"{format_temp(warmest.temperature_c, unit)} at {weather.clock_label(warmest.time_iso)}"),
            ("Coolest hourly reading", f"{format_temp(coolest.temperature_c, unit)} at {weather.clock_label(coolest.time_iso)}"),
        ])
    clouds = [hour.cloud_cover for hour in outlook if hour.cloud_cover is not None]
    if clouds:
        comfort.append(("Remaining cloud cover range" if today else "Cloud cover range", f"{min(clouds):.0f}–{max(clouds):.0f}%"))
    if low_vis:
        comfort.append(("Reduced visibility", f"{_visibility(low_vis.visibility_m)} at {weather.clock_label(low_vis.time_iso)}"))

    panels.extend([
        section("Wind", wind),
        section("Sun and UV", sunlight),
        section("Comfort and sky", comfort),
    ])
    return panels
