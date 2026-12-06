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
                    ft.Container(
                        padding=ft.Padding.only(top=6),
                        content=ft.FilledButton(
                            "View full forecast",
                            width=float("inf"),
                            height=44,
                            bgcolor=palette.pill_selected_bg,
                            color=palette.pill_selected_text,
                            on_click=on_open_details,
                        ),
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
    header_scroll: float = 0,
    on_header_scroll: Callable[[float], None] | None = None,
) -> ft.Control:
    """Build the scrollable, pull-to-refresh Forecast screen."""
    unit = settings.unit
    now = weather.local_now
    active_row: ft.Container | None = None
    card_vertical_padding = 6
    content_inset = 16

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
        chance_value = None
        if rain_chance is not None:
            chance_icon = ft.Icon(ft.Icons.WATER_DROP_ROUNDED, size=13, color=palette.accent)
            chance_value = ft.Text(
                f"{rain_chance:.0f}%",
                size=12,
                weight=ft.FontWeight.W_500,
                color=palette.text_secondary,
                no_wrap=True,
            )
        cells: list[ft.Control] = [
            ft.Container(width=rain_icon_width, alignment=ft.Alignment.CENTER_RIGHT, content=chance_icon),
            ft.Container(width=rain_value_width, alignment=ft.Alignment.CENTER_LEFT, content=chance_value),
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
            padding=ft.Padding.symmetric(horizontal=content_inset, vertical=14),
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
        spacing=10,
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
            ft.Text(
                "Forecast",
                size=20,
                weight=ft.FontWeight.BOLD,
                color=palette.text_primary,
            ),
        ],
    )

    heading = ft.Text(
        weather.location.name,
        size=20,
        weight=ft.FontWeight.BOLD,
        color=palette.text_primary,
        max_lines=2,
        overflow=ft.TextOverflow.ELLIPSIS,
    )

    location_height = 52
    toggle_height = 46
    toggle_bottom_padding = 8
    tab_toggle = segmented_control(
        options=[("hourly", "Today"), ("daily", "7 days")],
        selected_value=selected_tab,
        on_select=on_tab_change,
        palette=palette,
        height=toggle_height,
        bgcolor=palette.card_bg,
    )

    rows: list[ft.Control] = []
    if selected_tab == "hourly":
        section_title = "Hourly forecast"
        hourly_list = weather.upcoming_hours(now)
        if not hourly_list:
            rows.append(
                ft.Container(
                    padding=ft.Padding.symmetric(horizontal=content_inset, vertical=18),
                    content=ft.Text(
                        "No upcoming hourly forecasts for today.",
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
                        padding=ft.Padding.symmetric(horizontal=content_inset),
                        content=ft.Divider(height=1, color=palette.divider),
                    )
                )
    else:
        upcoming_days = [item for item in weather.daily if item.date_iso >= now.date().isoformat()]
        days = upcoming_days or weather.daily
        section_title = "7-day forecast" if upcoming_days else "Saved forecast"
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
                        padding=ft.Padding.symmetric(horizontal=content_inset),
                        content=ft.Divider(height=1, color=palette.divider),
                    )
                )

    section_heading = ft.Text(section_title, size=17, weight=ft.FontWeight.BOLD, color=palette.text_primary)

    forecast_card = ft.Container(
        padding=ft.Padding.symmetric(vertical=card_vertical_padding),
        border_radius=24,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        bgcolor=palette.card_bg,
        border=ft.Border.all(1, palette.card_border),
        content=ft.Column(spacing=0, controls=rows),
    )

    location_slot = ft.Container(
        height=location_height - header_scroll,
        visible=header_scroll < location_height,
        content=ft.Stack(controls=[
            ft.Container(
                top=0, left=16, right=16, height=location_height,
                alignment=ft.Alignment.CENTER_LEFT,
                content=heading,
            ),
        ]),
    )

    async def collapse_location(event: ft.OnScrollEvent) -> None:
        offset = min(location_height, max(0, event.pixels - event.min_scroll_extent))
        visible_height = location_height - offset
        if location_slot.height != visible_height:
            location_slot.height = visible_height
            location_slot.visible = visible_height > 0
            if on_header_scroll is not None:
                on_header_scroll(offset)
            location_slot.update()

    # Reserve the expanded header's space in the list so collapsing it never
    # changes the scroll offset or shifts the forecast rows twice.
    header_height = location_height + toggle_height + toggle_bottom_padding
    scroll_list = ft.ListView(
        key=f"forecast-list-{selected_tab}",
        expand=True,
        spacing=16,
        padding=ft.Padding.only(left=16, right=16, top=header_height + 16, bottom=16),
        on_scroll=collapse_location,
        scroll_interval=24,
        controls=[
            section_heading,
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

    refresh_list = ft.RefreshIndicator(
        expand=True,
        color=palette.accent,
        bgcolor=palette.card_bg,
        edge_offset=header_height,
        on_refresh=on_refresh,
        content=scroll_list,
    )
    return ft.Column(
        expand=True,
        spacing=0,
        controls=[
            ft.Container(
                padding=ft.Padding.only(left=16, right=16, top=16, bottom=8),
                bgcolor=palette.bg_top,
                content=top_bar,
            ),
            ft.Stack(
                expand=True,
                fit=ft.StackFit.EXPAND,
                controls=[
                    refresh_list,
                    ft.Container(
                        top=0, left=0, right=0,
                        bgcolor=palette.bg_top,
                        content=ft.Column(
                            tight=True,
                            spacing=0,
                            controls=[
                                location_slot,
                                ft.Container(
                                    padding=ft.Padding.only(left=16, right=16, bottom=toggle_bottom_padding),
                                    content=tab_toggle,
                                ),
                            ],
                        ),
                    ),
                ],
            ),
        ],
    )
