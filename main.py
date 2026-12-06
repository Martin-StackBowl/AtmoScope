"""AtmoScope — Weather dashboard built with Flet and Open-Meteo."""

from __future__ import annotations

import asyncio
from time import monotonic
from typing import Literal, Optional

import flet as ft

from models import AppSettings, ForecastItem, HourlyForecastItem, Location, WeatherData
from services.storage import load_state, save_state
from services.weather_api import (
    NetworkError,
    detect_location_by_ip,
    fetch_weather,
    search_locations,
)
from ui.forecast_details_view import build_forecast_details_view
from ui.forecast_view import build_forecast_view
from ui.home_view import build_home_view
from ui.settings_view import build_settings_view
from ui.theme import DARK_PALETTE, LIGHT_PALETTE, ThemePalette, resolve_palette

WEATHER_REFRESH_INTERVAL = 15 * 60
WEATHER_RETRY_INTERVAL = 15


class AtmoScopeApp:
    """Coordinates shared weather state, JSON persistence, navigation, and UI."""

    def __init__(self, page: ft.Page) -> None:
        self.page = page
        self.settings, self.weather = load_state()
        self.forecast_tab: str = "hourly"  # "hourly" | "daily"
        self._forecast_header_scroll = 0.0
        self._forecast_detail: tuple[WeatherData, ForecastItem] | None = None
        self._forecast_list_weather: WeatherData | None = None
        self.is_loading: bool = self.weather is None
        self.error_message: Optional[str] = None
        self._search_bar: Optional[ft.SearchBar] = None
        self._cleared_recents: Optional[list[Location]] = None
        self._search_request = 0
        self._weather_request = 0
        self._manual_refresh_trigger: Literal["button", "gesture"] | None = None
        self._rendered_weather_hour: int | None = None
        self._weather_lock = asyncio.Lock()
        self._weather_wakeup = asyncio.Event()
        self._page_connected = asyncio.Event()
        self._page_connected.set()
        self._next_weather_refresh = 0.0
        self._weather_retrying = False
        self._connectivity_types: frozenset[ft.ConnectivityType] | None = None

        self._apply_page_theme()
        self.page.on_platform_brightness_change = self._on_platform_brightness_change
        self.page.on_app_lifecycle_state_change = self._on_lifecycle_change
        self.page.on_view_pop = self._on_view_pop
        self._connectivity = ft.Connectivity(on_change=self._on_connectivity_change)
        self.page.views[0].controls.append(ft.Container(expand=True))
        self.render()

        self._weather_task = self.page.run_task(self._keep_weather_current)
        self.page.on_close = lambda _: self._weather_task.cancel()
        self.page.on_connect = self._on_page_reconnect
        self.page.on_disconnect = self._on_page_disconnect

    def _palette(self) -> ThemePalette:
        return resolve_palette(self.settings.appearance, self.page)

    def _apply_page_theme(self) -> None:
        mode_map = {
            "light": ft.ThemeMode.LIGHT,
            "dark": ft.ThemeMode.DARK,
            "system": ft.ThemeMode.SYSTEM,
        }
        self.page.theme_mode = mode_map.get(
            self.settings.appearance, ft.ThemeMode.SYSTEM
        )
        self.page.theme = self._build_theme(LIGHT_PALETTE)
        self.page.dark_theme = self._build_theme(DARK_PALETTE)

    def _build_theme(self, palette: ThemePalette) -> ft.Theme:
        icon_brightness = ft.Brightness.LIGHT if palette.is_dark else ft.Brightness.DARK
        return ft.Theme(
            color_scheme_seed=palette.accent,
            color_scheme=ft.ColorScheme(
                primary=palette.accent,
                surface=palette.bg_top,
                surface_container=palette.card_bg,
                on_surface=palette.text_primary,
                on_surface_variant=palette.text_secondary,
                outline_variant=palette.card_border,
            ),
            system_overlay_style=ft.SystemOverlayStyle(
                status_bar_color=palette.bg_top,
                status_bar_icon_brightness=icon_brightness,
                status_bar_brightness=(
                    ft.Brightness.DARK if palette.is_dark else ft.Brightness.LIGHT
                ),
                system_navigation_bar_color=palette.bg_bottom,
                system_navigation_bar_icon_brightness=icon_brightness,
            ),
        )

    def _on_platform_brightness_change(self, _: ft.ControlEvent) -> None:
        if self.settings.appearance == "system":
            self.render()

    def _show_error_banner(self, message: str) -> None:
        inverse_palette = LIGHT_PALETTE if self._palette().is_dark else DARK_PALETTE
        self.page.show_dialog(
            ft.SnackBar(
                content=ft.Text(message, color=inverse_palette.text_primary, size=13),
                bgcolor=inverse_palette.card_bg,
                show_close_icon=True,
                close_icon_color=inverse_palette.text_primary,
                duration=4000,
            )
        )

    def render(self) -> None:
        """Rebuild active screen into the root container."""
        if self.weather is not None:
            self._rendered_weather_hour = int(self.weather.local_now.timestamp() // 3600)
        palette = self._palette()
        view = self.page.views[-1]
        view.bgcolor = palette.bg_top

        if view.route == "/forecast" and self.weather is not None:
            weather = self.weather
            self._forecast_list_weather = weather
            view_control = build_forecast_view(
                palette=palette,
                settings=self.settings,
                weather=weather,
                selected_tab=self.forecast_tab,
                on_tab_change=self._on_forecast_tab_change,
                on_back=self._go_back,
                on_refresh=self._on_manual_refresh,
                on_open_details=lambda item: self._go_forecast_details(weather, item),
                header_scroll=self._forecast_header_scroll,
                on_header_scroll=self._on_forecast_header_scroll,
            )
        elif view.route == "/forecast/details" and self._forecast_detail is not None:
            weather, item = self._forecast_detail
            fresh = self.weather
            cached_period = False
            if fresh is not None and fresh is not weather:
                matching_item = None
                if fresh.location == weather.location:
                    if isinstance(item, HourlyForecastItem):
                        selected_time = weather.forecast_time(item.time_iso).timestamp()
                        matching_item = next(
                            (hour for hour in fresh.hourly
                             if fresh.forecast_time(hour.time_iso).timestamp() == selected_time),
                            None,
                        )
                    else:
                        matching_item = next(
                            (day for day in fresh.daily if day.date_iso == item.date_iso),
                            None,
                        )
                if matching_item is not None:
                    weather, item = fresh, matching_item
                    self._forecast_detail = (weather, item)
                else:
                    cached_period = True
            view_control = build_forecast_details_view(
                weather=weather,
                item=item,
                palette=palette,
                unit=self.settings.unit,
                on_back=self._go_back,
                on_refresh=self._on_manual_refresh,
                cached_period=cached_period,
            )
        elif view.route == "/settings":
            view_control = build_settings_view(
                palette=palette,
                settings=self.settings,
                on_change_appearance=self._change_appearance,
                on_change_unit=self._change_unit,
                on_back=self._go_back,
            )
        else:
            if self._search_bar is None:
                self._search_bar = self._build_search_bar()
            view_control = build_home_view(
                palette=palette,
                settings=self.settings,
                weather=self.weather,
                is_loading=self.is_loading,
                error_message=self.error_message,
                search_bar=self._search_bar,
                on_open_forecast=self._go_forecast,
                on_open_settings=self._go_settings,
                on_refresh=self._on_manual_refresh,
                on_refresh_button=self._on_refresh_button,
                is_refreshing_from_button=self._manual_refresh_trigger == "button",
                on_retry=self._on_retry,
            )

        root_container = view.controls[0]
        root_container.gradient = ft.LinearGradient(
            begin=ft.Alignment.TOP_CENTER,
            end=ft.Alignment.BOTTOM_CENTER,
            colors=[palette.bg_top, palette.bg_bottom],
        )
        root_container.content = ft.SafeArea(content=view_control)
        self.page.update()

    def _build_search_bar(self) -> ft.SearchBar:
        hint = "Search for a location"

        async def open_search(_: ft.ControlEvent) -> None:
            bar.value = ""
            self._queue_search(bar)
            await bar.open_view()

        async def back(_: ft.ControlEvent) -> None:
            await self._close_search(bar)

        async def clear(_: ft.ControlEvent) -> None:
            bar.value = ""
            self._queue_search(bar)

        async def search_change(event: ft.ControlEvent) -> None:
            self._queue_search(event.control, delay=0.3)

        async def search_submit(event: ft.ControlEvent) -> None:
            self._queue_search(event.control)

        bar = ft.SearchBar(
            full_screen=True,
            bar_hint_text=hint,
            view_hint_text="Search for a location",
            bar_bgcolor=ft.Colors.SURFACE_CONTAINER,
            bar_border_side=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT),
            bar_shape=ft.StadiumBorder(),
            bar_elevation=2,
            bar_shadow_color=ft.Colors.with_opacity(0.12, ft.Colors.SHADOW),
            bar_padding=ft.Padding.symmetric(horizontal=16),
            bar_size_constraints=ft.BoxConstraints(min_height=50, max_height=50),
            bar_text_style=ft.TextStyle(size=14, color=ft.Colors.ON_SURFACE),
            bar_hint_text_style=ft.TextStyle(size=14, color=ft.Colors.ON_SURFACE_VARIANT),
            bar_leading=ft.Icon(ft.Icons.LOCATION_ON_OUTLINED, color=ft.Colors.PRIMARY, size=20),
            bar_trailing=[
                ft.IconButton(
                    icon=ft.Icons.SEARCH_ROUNDED,
                    icon_color=ft.Colors.ON_SURFACE,
                    icon_size=20,
                    tooltip="Search city",
                    on_click=open_search,
                ),
            ],
            view_bgcolor=ft.Colors.SURFACE,
            divider_color=ft.Colors.OUTLINE_VARIANT,
            view_header_height=60,
            view_bar_padding=ft.Padding.symmetric(horizontal=12),
            view_header_text_style=ft.TextStyle(size=16, color=ft.Colors.ON_SURFACE),
            view_hint_text_style=ft.TextStyle(size=16, color=ft.Colors.ON_SURFACE_VARIANT),
            view_leading=ft.IconButton(
                icon=ft.Icons.ARROW_BACK_ROUNDED,
                icon_color=ft.Colors.ON_SURFACE,
                tooltip="Back",
                on_click=back,
            ),
            view_trailing=[
                ft.IconButton(
                    icon=ft.Icons.CLOSE_ROUNDED,
                    icon_color=ft.Colors.ON_SURFACE,
                    tooltip="Clear search",
                    opacity=0,
                    disabled=True,
                    on_click=clear,
                ),
            ],
            on_change=search_change,
            on_submit=search_submit,
            on_tap=open_search,
        )
        return bar

    async def _close_search(self, bar: ft.SearchBar) -> None:
        self._search_request += 1
        await bar.close_view("")
        bar.value = ""
        self._queue_search(bar)

    async def _keep_weather_current(self) -> None:
        while True:
            await self.page.wait_until_visible()
            await self._page_connected.wait()
            self._weather_wakeup.clear()
            delay = self._next_weather_refresh - monotonic()
            if delay > 0:
                try:
                    await asyncio.wait_for(self._weather_wakeup.wait(), timeout=delay)
                except asyncio.TimeoutError:
                    pass
                continue

            if await self._sync_weather(self._weather_request, automatic=True):
                self.render()

    def _refresh_soon(self) -> None:
        self._next_weather_refresh = 0.0
        self._weather_wakeup.set()

    async def _on_connectivity_change(self, event: ft.ConnectivityChangeEvent) -> None:
        previous = self._connectivity_types
        connected = frozenset(event.connectivity) - {ft.ConnectivityType.NONE}
        self._connectivity_types = connected
        if connected and ((previous is not None and connected != previous) or self._weather_retrying):
            self._refresh_soon()

    async def _on_page_reconnect(self, _: ft.ControlEvent) -> None:
        self._page_connected.set()
        self._refresh_soon()

    async def _on_page_disconnect(self, _: ft.ControlEvent) -> None:
        self._page_connected.clear()
        self._weather_wakeup.set()

    async def _sync_weather(
        self,
        request: int,
        *,
        selected_location: Location | None = None,
        automatic: bool = False,
    ) -> bool:
        async with self._weather_lock:
            if request != self._weather_request or (automatic and self._next_weather_refresh > monotonic()):
                return False
            connections = self._connectivity_types
            try:
                location = selected_location or (self.weather.location if self.weather else None)
                if location is None:
                    location = await detect_location_by_ip()
                fresh = await fetch_weather(location)
            except NetworkError as exc:
                if request != self._weather_request:
                    return False
                self._weather_retrying = True
                reconnected = self._connectivity_types and self._connectivity_types != connections
                self._next_weather_refresh = monotonic() + (0 if reconnected else WEATHER_RETRY_INTERVAL)
                self._weather_wakeup.set()
                if self.weather is None:
                    changed = self.is_loading or self.error_message != str(exc)
                    self.is_loading = False
                    self.error_message = str(exc)
                    return changed
                if not automatic:
                    self._show_error_banner(str(exc))
                return False

            if request != self._weather_request:
                return False
            self.weather = fresh
            self.error_message = None
            self.is_loading = False
            if selected_location is not None:
                self._cleared_recents = None
                self.settings.remember_location(fresh.location)
            save_state(self.settings, fresh)
            self._weather_retrying = False
            self._next_weather_refresh = monotonic() + WEATHER_REFRESH_INTERVAL
            self._weather_wakeup.set()
            return True

    async def _on_manual_refresh(self) -> None:
        await self._refresh_weather("gesture")

    async def _on_lifecycle_change(self, event: ft.AppLifecycleStateChangeEvent) -> None:
        if event.state != ft.AppLifecycleState.RESUME:
            return
        if self._weather_retrying:
            self._refresh_soon()
        if self.weather is not None and (
            int(self.weather.local_now.timestamp() // 3600) != self._rendered_weather_hour
        ):
            self.render()

    async def _on_refresh_button(self) -> None:
        await self._refresh_weather("button")

    async def _refresh_weather(self, trigger: Literal["button", "gesture"]) -> None:
        if self._manual_refresh_trigger is not None:
            return

        self._manual_refresh_trigger = trigger
        needs_render = trigger == "button"
        request = self._weather_request
        try:
            if trigger == "button":
                self.render()
            needs_render = await self._sync_weather(request) or needs_render
        finally:
            self._manual_refresh_trigger = None
            if needs_render:
                self.render()

    async def _on_retry(self) -> None:
        self.is_loading = True
        self.error_message = None
        self.render()
        self._refresh_soon()

    def _queue_search(self, bar: ft.SearchBar, delay: float = 0) -> None:
        self._search_request += 1
        query = (bar.value or "").strip()
        if bar.view_trailing:
            # Keep the trailing control mounted when the search view opens.
            clear_button = bar.view_trailing[0]
            clear_button.opacity = 1 if bar.value else 0
            clear_button.disabled = not bar.value
        bar.controls = self._recent_search_controls(bar) if not query else []
        self.page.update(bar)
        if len(query) >= 2:
            self.page.run_task(self._search_task, bar, query, self._search_request, delay)

    async def _search_task(
        self, bar: ft.SearchBar, query: str, request: int, delay: float
    ) -> None:
        if delay:
            await asyncio.sleep(delay)
        if request != self._search_request or bar is not self._search_bar:
            return

        async def show_loading() -> None:
            await asyncio.sleep(0.2)
            if request != self._search_request or bar is not self._search_bar:
                return
            # The native search view scrolls suggestions above the keyboard.
            bar.controls = [
                self._search_suggestion_content(
                    ft.Container(
                        alignment=ft.Alignment.CENTER,
                        content=ft.ProgressRing(
                            width=24,
                            height=24,
                            stroke_width=2,
                            color=ft.Colors.PRIMARY,
                            semantics_label="Searching cities",
                        ),
                    )
                )
            ]
            self.page.update(bar)

        loading_feedback = asyncio.create_task(show_loading())
        try:
            results = await search_locations(query)
            message = f"No results for '{query}'. Try a nearby town or city."
        except NetworkError as exc:
            results = []
            message = str(exc)
        finally:
            loading_feedback.cancel()
        if request != self._search_request or bar is not self._search_bar:
            return

        content = (
            self._search_location_list(bar, results)
            if results else ft.Text(message, color=ft.Colors.ON_SURFACE_VARIANT)
        )
        bar.controls = [self._search_suggestion_content(content)]
        self.page.update(bar)

    def _recent_search_controls(self, bar: ft.SearchBar) -> list[ft.Control]:
        if self._cleared_recents is not None:
            cleared = self._cleared_recents

            async def undo(_: ft.ControlEvent) -> None:
                if self._cleared_recents is cleared and bar is self._search_bar:
                    self.settings.recent_locations = cleared
                    self._cleared_recents = None
                    save_state(self.settings, self.weather)
                    self._queue_search(bar)

            return [
                self._search_suggestion_content(ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[ft.Text("Recents cleared"), ft.TextButton("Undo", on_click=undo)],
                ))
            ]

        recents = self.settings.recent_locations
        if not recents:
            return []

        async def clear(_: ft.ControlEvent) -> None:
            if bar is not self._search_bar or self.settings.recent_locations is not recents:
                return
            self._cleared_recents = recents
            self.settings.recent_locations = []
            save_state(self.settings, self.weather)
            self._queue_search(bar)
            self.page.run_task(self._expire_recents_undo, recents)

        return [self._search_suggestion_content(ft.Column(controls=[
            ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                controls=[
                    ft.Text("Recents", weight=ft.FontWeight.W_600),
                    ft.TextButton("Clear", on_click=clear),
                ],
            ),
            self._search_location_list(bar, recents),
        ]))]

    async def _expire_recents_undo(self, cleared: list[Location]) -> None:
        await asyncio.sleep(5)
        if self._cleared_recents is cleared:
            self._cleared_recents = None
            bar = self._search_bar
            if bar is not None and not (bar.value or "").strip():
                self._queue_search(bar)

    def _search_location_list(self, bar: ft.SearchBar, locations: list[Location]) -> ft.Container:
        request = self._search_request

        async def select(_: ft.ControlEvent, location: Location) -> None:
            if request != self._search_request or bar is not self._search_bar:
                return
            self._weather_request += 1
            weather_request = self._weather_request
            await self._close_search(bar)
            await self._load_location_task(location, weather_request)

        def bind_selection(location: Location):
            async def on_click(event: ft.ControlEvent) -> None:
                await select(event, location)

            return on_click

        rows = [
            ft.ListTile(
                leading=ft.Icon(ft.Icons.LOCATION_ON_OUTLINED, color=ft.Colors.PRIMARY),
                title=ft.Text(
                    location.name,
                    color=ft.Colors.ON_SURFACE,
                    weight=ft.FontWeight.W_600,
                ),
                subtitle=ft.Text(
                    ", ".join(filter(None, (location.region, location.country)))
                    or f"{location.latitude:.2f}, {location.longitude:.2f}",
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
                on_click=bind_selection(location),
            )
            for location in locations
        ]
        card_contents: list[ft.Control] = []
        for row in rows:
            if card_contents:
                card_contents.append(
                    ft.Container(
                        padding=ft.Padding.symmetric(horizontal=16),
                        content=ft.Divider(height=1, color=ft.Colors.OUTLINE_VARIANT),
                    )
                )
            card_contents.append(row)
        return ft.Container(
            bgcolor=ft.Colors.SURFACE_CONTAINER,
            border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
            border_radius=24,
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            content=ft.Column(spacing=0, controls=card_contents),
        )

    def _search_suggestion_content(self, content: ft.Control) -> ft.SafeArea:
        return ft.SafeArea(
            avoid_intrusions_top=False,
            content=ft.Container(padding=ft.Padding.all(16), content=content),
        )

    async def _load_location_task(self, location: Location, request: int) -> None:
        if self.weather is None:
            self.is_loading = True
            self.render()
        if await self._sync_weather(request, selected_location=location):
            self.render()

    def _go_forecast(self) -> None:
        if self.weather is None:
            return
        self.forecast_tab = "hourly"
        self._forecast_header_scroll = 0.0
        self._open_screen("/forecast")

    def _go_forecast_details(self, weather: WeatherData, item: ForecastItem) -> None:
        if self.page.views[-1].route != "/forecast":
            return
        self._forecast_detail = (weather, item)
        self.page.views.append(
            ft.View(route="/forecast/details", padding=0, controls=[ft.Container(expand=True)])
        )
        self.render()

    def _go_back(self) -> None:
        if len(self.page.views) <= 1:
            return
        closed = self.page.views.pop()
        if closed.route != "/forecast/details" or self._forecast_detail is None:
            self.render()
            return
        self._forecast_detail = None
        if (
            self.weather is self._forecast_list_weather
            and self.page.views[-1].bgcolor == self._palette().bg_top
        ):
            self.page.update()
        else:
            self.render()

    def _on_view_pop(self, event: ft.ViewPopEvent) -> None:
        if event.view is self.page.views[-1]:
            self._go_back()

    def _on_forecast_tab_change(self, tab: str) -> None:
        if self.forecast_tab != tab:
            self._forecast_header_scroll = 0.0
        self.forecast_tab = tab
        self.render()

    def _on_forecast_header_scroll(self, offset: float) -> None:
        self._forecast_header_scroll = offset

    def _go_settings(self) -> None:
        self._open_screen("/settings")

    def _open_screen(self, route: str) -> None:
        if len(self.page.views) > 1:
            return
        self._search_request += 1
        self._search_bar = None
        self.page.views.append(
            ft.View(route=route, padding=0, controls=[ft.Container(expand=True)])
        )
        self.render()

    def _change_appearance(self, appearance: str) -> None:
        self.settings.appearance = appearance
        save_state(self.settings, self.weather)
        self._apply_page_theme()
        self.render()

    def _change_unit(self, unit: str) -> None:
        self.settings.unit = unit
        save_state(self.settings, self.weather)
        self.render()


def main(page: ft.Page) -> None:
    """Configure window/page properties and launch AtmoScope."""
    page.title = "AtmoScope"
    page.padding = 0
    page.window.icon = "icon.ico"
    page.window.width = 412
    page.window.height = 860
    page.window.min_width = 360
    page.window.min_height = 640
    AtmoScopeApp(page)


if __name__ == "__main__":
    ft.run(main, assets_dir="assets")
