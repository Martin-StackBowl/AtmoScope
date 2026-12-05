"""Forecast screen UI (Today and 7-day views) for AtmoScope."""

from __future__ import annotations

from datetime import date
from statistics import mean
from typing import Awaitable, Callable

import flet as ft

from models import AppSettings, ForecastItem, HourlyForecastItem, WeatherData
from services.weather_api import daily_condition, wmo_to_info
from services.storage import format_temp
from ui.theme import ThemePalette
from ui.widgets import segmented_control, weather_detail_card, weather_icon


def _forecast_quick_view(
    item: ForecastItem,
    weather: WeatherData,
    palette: ThemePalette,
    on_dismiss: Callable[[], Awaitable[None]],
    on_open_details: Callable[[], Awaitable[None]],
) -> ft.BottomSheet:
    if isinstance(item, HourlyForecastItem):
        moment = weather.forecast_time(item.time_iso)
        hour = weather.clock_label(item.time_iso)
        title = f"{moment:%a} {moment.day} {moment:%b} · {hour}"
        cloud_cover, uv, wind, humidity = (
            item.cloud_cover,
            item.uv_index,
            item.wind_speed_kmh,
            item.humidity,
        )
        cloud_caption = wind_caption = humidity_caption = f"At {hour}"
        uv_caption = weather.hour_window(item.time_iso)
    else:
        day = date.fromisoformat(item.date_iso)
        title = f"{day:%A} {day.day} {day:%B}"
        if day == weather.local_now.date():
            title = f"Today · {day.day} {day:%B}"
        uv, wind, humidity = (
            item.uv_index_max,
            item.wind_speed_max_kmh,
            item.humidity_mean,
        )
        hours = weather.hours_on_date(day)
        hourly_cloud_cover = [hour.cloud_cover for hour in hours if hour.cloud_cover is not None]
        cloud_cover = mean(hourly_cloud_cover) if hourly_cloud_cover else None
        uv_caption = wind_caption = "Daily peak"
        humidity_caption = "Daily average"
        cloud_times = {weather.forecast_time(hour.time_iso).timestamp() for hour in hours if hour.cloud_cover is not None}
        cloud_caption = "Daily average" if len(cloud_times) == weather.hours_in_date(day) else "Available hours"

    def card(
        icon: ft.IconData, label: str, value: str | None, caption: str, color: str
    ) -> ft.Semantics:
        label_details = f"{value}, {caption}" if value is not None else "Unavailable"
        return ft.Semantics(
            expand=True,
            container=True,
            label=f"{label}, {label_details}",
            exclude_semantics=True,
            content=weather_detail_card(
                palette, icon, color, label, value or "—", caption if value else "Unavailable"
            ),
        )

    return ft.BottomSheet(
        bgcolor=palette.bg_top,
        draggable=True,
        show_drag_handle=True,
        scrollable=True,
        on_dismiss=on_dismiss,
        content=ft.SafeArea(
            avoid_intrusions_top=False,
            content=ft.Column(
                tight=True,
                spacing=10,
                controls=[
                    ft.Text(
                        title,
                        size=20,
                        weight=ft.FontWeight.BOLD,
                        color=palette.text_primary,
                    ),
                    ft.Row(
                        spacing=10,
                        controls=[
                            card(
                                ft.Icons.WB_SUNNY_OUTLINED,
                                "UV index",
                                f"{uv:g}" if uv is not None else None,
                                uv_caption,
                                palette.sun,
                            ),
                            card(
                                ft.Icons.CLOUD_OUTLINED,
                                "Cloud cover",
                                f"{cloud_cover:.0f}%" if cloud_cover is not None else None,
                                cloud_caption,
                                palette.cloud,
                            ),
                        ],
                    ),
                    ft.Row(
                        spacing=10,
                        controls=[
                            card(
                                ft.Icons.WATER_DROP_OUTLINED,
                                "Humidity",
                                f"{humidity:.0f}%" if humidity is not None else None,
                                humidity_caption,
                                palette.cloud,
                            ),
                            card(
                                ft.Icons.AIR_ROUNDED,
                                "Wind speed",
                                f"{wind:.0f} km/h" if wind is not None else None,
                                wind_caption,
                                palette.cloud,
                            ),
                        ],
                    ),
                    ft.FilledButton(
                        "View full forecast",
                        width=float("inf"),
                        height=44,
                        bgcolor=palette.pill_selected_bg,
                        color=palette.pill_selected_text,
                        on_click=on_open_details,
                    ),
                ],
            ),
            minimum_padding=ft.Padding.only(left=16, right=16, bottom=16),
        ),
    )


def build_forecast_view(
    *,
    palette: ThemePalette,
    settings: AppSettings,
    weather: WeatherData,
    selected_tab: str,
    on_tab_change: Callable[[str], None],
    on_back: Callable[[], None],
    on_refresh: Callable[[], Awaitable[None]],
    on_open_details: Callable[[ForecastItem], None],
) -> ft.Control:
    """Build the scrollable, pull-to-refresh Forecast screen."""
    unit = settings.unit
    now = weather.local_now
    active_row: ft.Container | None = None
    card_padding = 6
    content_inset = 16
    row_side_padding = content_inset - card_padding

    def row_summary(title: str, condition: str) -> ft.Column:
        return ft.Column(
            expand=True,
            spacing=2,
            controls=[
                ft.Text(title, size=15, weight=ft.FontWeight.BOLD, color=palette.text_primary),
                ft.Text(condition, size=12, color=palette.text_secondary),
            ],
        )

    rain_icon_width = 14
    rain_value_width = 38
    weather_icon_width = 30
    temperature_width = 46

    def row_readings(
        icon_key: str,
        rain_chance: float | None,
        temperature: str,
        low_temperature: str | None = None,
    ) -> ft.Row:
        temperature_size = 19 if low_temperature is None else 17
        chance_icon = None
        chance_text = None
        if rain_chance is not None:
            chance_icon = ft.Icon(ft.Icons.WATER_DROP_ROUNDED, size=13, color=palette.accent)
            chance_text = ft.Text(
                f"{rain_chance:.0f}%",
                size=12,
                weight=ft.FontWeight.W_500,
                color=palette.text_secondary,
                no_wrap=True,
            )
        cells: list[ft.Control] = [
            ft.Container(width=rain_icon_width, alignment=ft.Alignment.CENTER_RIGHT, content=chance_icon),
            ft.Container(width=rain_value_width, alignment=ft.Alignment.CENTER_LEFT, content=chance_text),
            ft.Container(
                width=weather_icon_width,
                height=34,
                alignment=ft.Alignment.CENTER,
                content=weather_icon(icon_key, palette, size=28),
            ),
            ft.Container(
                width=temperature_width,
                alignment=ft.Alignment.CENTER,
                content=ft.Text(
                    temperature,
                    size=temperature_size,
                    weight=ft.FontWeight.BOLD,
                    color=palette.text_primary,
                    no_wrap=True,
                ),
            ),
        ]
        if low_temperature is not None:
            cells.append(ft.Container(
                width=temperature_width,
                alignment=ft.Alignment.CENTER,
                content=ft.Text(
                    low_temperature,
                    size=temperature_size,
                    color=palette.text_secondary,
                    no_wrap=True,
                ),
            ))
        return ft.Row(spacing=2, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=cells)

    def selectable_row(
        item: ForecastItem,
        content: ft.Row,
        description: str,
    ) -> ft.Semantics:
        async def select(event: ft.ControlEvent) -> None:
            nonlocal active_row
            if active_row is not None:
                return
            page = event.page
            details_requested = False

            async def dismiss() -> None:
                nonlocal active_row
                active_row = None
                row.bgcolor = ft.Colors.TRANSPARENT
                accessible_row.selected = False
                if details_requested:
                    on_open_details(item)
                else:
                    page.update()

            async def open_details() -> None:
                nonlocal details_requested
                if sheet.open:
                    details_requested = page.pop_dialog() is sheet

            active_row = row
            row.bgcolor = palette.highlight_row_bg
            accessible_row.selected = True
            accessible_row.update()
            sheet = _forecast_quick_view(item, weather, palette, dismiss, open_details)
            page.show_dialog(sheet)

        row = ft.Container(
            padding=ft.Padding.symmetric(horizontal=row_side_padding, vertical=14),
            border_radius=18,
            bgcolor=ft.Colors.TRANSPARENT,
            ink=True,
            on_click=select,
            content=content,
        )
        accessible_row = ft.Semantics(
            content=row,
            button=True,
            selected=False,
            label=description,
            exclude_semantics=True,
            on_tap=select,
        )
        return accessible_row

    top_bar = ft.Row(
        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.IconButton(
                icon=ft.Icons.ARROW_BACK_ROUNDED,
                icon_color=palette.text_primary,
                icon_size=24,
                bgcolor=palette.header_button_bg,
                width=44,
                height=44,
                tooltip="Back to Home",
                on_click=lambda _: on_back(),
            ),
            ft.Row(
                spacing=4,
                alignment=ft.MainAxisAlignment.END,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Icon(
                        ft.Icons.LOCATION_ON_OUTLINED,
                        color=palette.accent,
                        size=16,
                    ),
                    ft.Text(
                        weather.location.name,
                        size=13,
                        weight=ft.FontWeight.W_600,
                        color=palette.accent,
                        max_lines=1,
                        overflow=ft.TextOverflow.ELLIPSIS,
                    ),
                ],
                expand=True,
            ),
        ],
    )

    heading = ft.Column(
        spacing=2,
        controls=[
            ft.Text(
                "Your forecast",
                size=26,
                weight=ft.FontWeight.BOLD,
                color=palette.text_primary,
            ),
            ft.Text(
                "Understand how the weather will change.",
                size=14,
                color=palette.text_secondary,
            ),
        ],
    )

    tab_toggle = segmented_control(
        options=[("hourly", "Today"), ("daily", "7 days")],
        selected_value=selected_tab,
        on_select=on_tab_change,
        palette=palette,
        bgcolor=palette.card_bg,
    )

    rows: list[ft.Control] = []
    if selected_tab == "hourly":
        section_note = "Precipitation covers the hour ending at each time."
        section_header = ft.Text(
            "Hourly forecast",
            size=17,
            weight=ft.FontWeight.BOLD,
            color=palette.text_primary,
        )
        hourly_list = weather.upcoming_hours(now)
        interval_hours = weather.upcoming_hours(now, ending_today=True)
        midnight = next((hour for hour in interval_hours
                         if weather.forecast_time(hour.time_iso).date() != now.date()), None)
        if not hourly_list:
            rows.append(
                ft.Container(
                    padding=ft.Padding.symmetric(horizontal=row_side_padding, vertical=18),
                    content=ft.Text(
                        "No more temperature readings before midnight." if midnight else "No upcoming hourly forecasts for today.",
                        size=13,
                        color=palette.text_secondary,
                    ),
                )
            )
        for idx, item in enumerate(hourly_list):
            time_display = weather.clock_label(item.time_iso)
            condition, icon = wmo_to_info(item.weather_code, item.is_day)
            rain_chance = item.precipitation_probability
            rain_description = (
                f", precipitation chance {rain_chance:.0f}% from {weather.hour_window(item.time_iso)}"
                if rain_chance is not None else ", precipitation chance unavailable"
            )
            rows.append(
                selectable_row(
                    item,
                    description=(
                        f"{time_display}, {condition}, "
                        f"{format_temp(item.temperature_c, unit)}{rain_description}"
                    ),
                    content=ft.Row(
                        spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            row_summary(time_display, condition),
                            row_readings(
                                icon,
                                rain_chance,
                                format_temp(item.temperature_c, unit),
                            ),
                        ],
                    ),
                )
            )
            if idx < len(hourly_list) - 1:
                rows.append(
                    ft.Container(
                        padding=ft.Padding.symmetric(horizontal=row_side_padding),
                        content=ft.Divider(height=1, color=palette.divider),
                    )
                )
        if midnight:
            chance = midnight.precipitation_probability
            chance_label = f"{chance:.0f}%" if chance is not None else "unavailable"
            end = weather.forecast_time(midnight.time_iso)
            window = "through midnight" if (end.hour, end.minute) == (0, 0) else weather.hour_window(midnight.time_iso)
            rows.extend([
                ft.Container(padding=ft.Padding.symmetric(horizontal=row_side_padding), content=ft.Divider(height=1, color=palette.divider)),
                ft.Container(
                    padding=ft.Padding.symmetric(horizontal=row_side_padding, vertical=14),
                    content=ft.Text(f"Precipitation chance {window}: {chance_label}", size=12, color=palette.text_secondary),
                ),
            ])
    else:
        upcoming_days = [item for item in weather.daily if item.date_iso >= now.date().isoformat()]
        days = upcoming_days or weather.daily
        section_note = "Conditions may occur for only part of the day. Percentages show the highest hourly chance of precipitation."
        section_header = ft.Text(
                "7-day forecast" if upcoming_days else "Saved forecast",
                size=17,
                weight=ft.FontWeight.BOLD,
                color=palette.text_primary,
            )
        for idx, item in enumerate(days):
            condition = daily_condition(item, weather, compact=True)
            condition_description = daily_condition(item, weather)
            day_label = weather.date_label(item.date_iso, now.date())
            rain_chance = item.precipitation_probability_max
            rain_description = (
                f", peak hourly precipitation chance {rain_chance:.0f}%"
                if rain_chance is not None else ", peak hourly precipitation chance unavailable"
            )
            rows.append(
                selectable_row(
                    item,
                    description=(
                        f"{day_label}, {condition_description}, "
                        f"high {format_temp(item.temp_max_c, unit)}, "
                        f"low {format_temp(item.temp_min_c, unit)}{rain_description}"
                    ),
                    content=ft.Row(
                        spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            row_summary(day_label, condition),
                            row_readings(
                                item.icon_key,
                                rain_chance,
                                format_temp(item.temp_max_c, unit),
                                format_temp(item.temp_min_c, unit),
                            ),
                        ],
                    ),
                )
            )
            if idx < len(days) - 1:
                rows.append(
                    ft.Container(
                        padding=ft.Padding.symmetric(horizontal=row_side_padding),
                        content=ft.Divider(height=1, color=palette.divider),
                    )
                )

    forecast_card = ft.Container(
        padding=ft.Padding.all(card_padding),
        border_radius=24,
        bgcolor=palette.card_bg,
        border=ft.Border.all(1, palette.card_border),
        content=ft.Column(spacing=0, controls=rows),
    )

    scroll_list = ft.ListView(
        expand=True,
        spacing=16,
        padding=ft.Padding.symmetric(horizontal=16, vertical=16),
        controls=[
            top_bar,
            heading,
            tab_toggle,
            ft.Column(spacing=4, controls=[
                section_header,
                ft.Text(section_note, size=12, color=palette.text_secondary),
            ]),
            forecast_card,
            ft.Container(
                padding=ft.Padding.only(top=4, bottom=12),
                alignment=ft.Alignment.CENTER,
                content=ft.Text(
                    "Powered by Open-Meteo",
                    size=12,
                    color=palette.text_secondary,
                ),
            ),
        ],
    )

    return ft.RefreshIndicator(
        expand=True,
        color=palette.accent,
        bgcolor=palette.card_bg,
        on_refresh=on_refresh,
        content=scroll_list,
    )
