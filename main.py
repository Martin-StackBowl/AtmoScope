"""AtmoScope — Weather dashboard built with Flet and Open-Meteo."""

from __future__ import annotations

import asyncio
from typing import Literal, Optional

import flet as ft

from models import AppSettings, Location, WeatherData
from services.storage import load_state, save_state
from services.weather_api import (
    NetworkError,
    detect_location_by_ip,
    fetch_weather,
    search_locations,
)
from ui.forecast_view import build_forecast_view
from ui.home_view import build_home_view
from ui.settings_view import build_settings_view
from ui.theme import DARK_PALETTE, LIGHT_PALETTE, ThemePalette, resolve_palette


class AtmoScopeApp:
    """Coordinates shared weather state, JSON persistence, navigation, and UI."""

    def __init__(self, page: ft.Page) -> None:
        self.page = page
        self.settings, self.weather = load_state()
        self.route: str = "home"  # "home" | "forecast" | "settings"
        self.forecast_tab: str = "hourly"  # "hourly" | "daily"
        self.is_loading: bool = self.weather is None
        self.error_message: Optional[str] = None
        self._search_bar: Optional[ft.SearchBar] = None
        self._search_request = 0
        self._weather_request = 0
        self._manual_refresh_trigger: Literal["button", "gesture"] | None = None

        self._root_container = ft.Container(expand=True)
        self._apply_page_theme()
        self.page.add(self._root_container)
        self.render()

        # Always attempt a background refresh on launch (cache-first if offline)
        self.page.run_task(self._initial_sync)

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
        palette = self._palette()
        self.page.bgcolor = palette.bg_top
        self.page.theme = ft.Theme(color_scheme_seed=palette.accent)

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
        palette = self._palette()
        self.page.bgcolor = palette.bg_top

        if self.route == "forecast" and self.weather is not None:
            view_control = build_forecast_view(
                palette=palette,
                settings=self.settings,
                weather=self.weather,
                selected_tab=self.forecast_tab,
                on_tab_change=self._on_forecast_tab_change,
                on_back=self._go_home,
                on_refresh=self._on_manual_refresh,
            )
        elif self.route == "settings":
            view_control = build_settings_view(
                palette=palette,
                settings=self.settings,
                on_change_appearance=self._change_appearance,
                on_change_unit=self._change_unit,
                on_back=self._go_home,
            )
        else:
            if self._search_bar is None:
                self._search_bar = self._build_search_bar(palette)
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

        self._root_container.gradient = ft.LinearGradient(
            begin=ft.Alignment.TOP_CENTER,
            end=ft.Alignment.BOTTOM_CENTER,
            colors=[palette.bg_top, palette.bg_bottom],
        )
        self._root_container.content = view_control
        self.page.update()

    def _build_search_bar(self, palette: ThemePalette) -> ft.SearchBar:
        hint = "Search for a location (e.g. Pretoria)"

        async def open_search(_: ft.ControlEvent) -> None:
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
            bar_bgcolor=palette.card_bg,
            bar_border_side=ft.BorderSide(1, palette.card_border),
            bar_shape=ft.StadiumBorder(),
            bar_elevation=2,
            bar_shadow_color="#30000000" if palette.is_dark else "#120B3553",
            bar_padding=ft.Padding.symmetric(horizontal=16),
            bar_size_constraints=ft.BoxConstraints(min_height=50, max_height=50),
            bar_text_style=ft.TextStyle(size=14, color=palette.text_primary),
            bar_hint_text_style=ft.TextStyle(size=14, color=palette.text_secondary),
            bar_leading=ft.Icon(ft.Icons.LOCATION_ON_OUTLINED, color=palette.accent, size=20),
            bar_trailing=[
                ft.IconButton(
                    icon=ft.Icons.SEARCH_ROUNDED,
                    icon_color=palette.text_primary,
                    icon_size=20,
                    tooltip="Search city",
                    on_click=open_search,
                ),
            ],
            view_bgcolor=palette.bg_top,
            divider_color=palette.divider,
            view_header_height=60,
            view_bar_padding=ft.Padding.symmetric(horizontal=12),
            view_header_text_style=ft.TextStyle(size=16, color=palette.text_primary),
            view_hint_text_style=ft.TextStyle(size=16, color=palette.text_secondary),
            view_leading=ft.IconButton(
                icon=ft.Icons.ARROW_BACK_ROUNDED,
                icon_color=palette.text_primary,
                tooltip="Back",
                on_click=back,
            ),
            view_trailing=[
                ft.IconButton(
                    icon=ft.Icons.CLOSE_ROUNDED,
                    icon_color=palette.text_primary,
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

    async def _initial_sync(self) -> None:
        """Launch sync: keep cached JSON if offline; update silently if online."""
        request = self._weather_request
        try:
            if self.weather is None:
                location = await detect_location_by_ip()
            else:
                location = self.weather.location

            fresh = await fetch_weather(location)
            if request != self._weather_request:
                return
            self.weather = fresh
            self.error_message = None
            self.is_loading = False
            save_state(self.settings, self.weather)
        except NetworkError as exc:
            if request != self._weather_request:
                return
            self.is_loading = False
            # Only show full-screen error on first run (no cached JSON yet)
            if self.weather is None:
                self.error_message = str(exc)
        self.render()

    async def _on_manual_refresh(self) -> None:
        await self._refresh_weather("gesture")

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

            if self.weather is None:
                location = await detect_location_by_ip()
            else:
                location = self.weather.location

            fresh = await fetch_weather(location)
            if request != self._weather_request:
                return
            self.weather = fresh
            self.error_message = None
            save_state(self.settings, self.weather)
            needs_render = True
        except NetworkError as exc:
            if request != self._weather_request:
                return
            if self.weather is None:
                self.error_message = str(exc)
                needs_render = True
            else:
                self._show_error_banner(str(exc))
        finally:
            self._manual_refresh_trigger = None
            if needs_render:
                self.render()

    def _on_retry(self) -> None:
        self.is_loading = True
        self.error_message = None
        self.render()
        self.page.run_task(self._initial_sync)

    def _queue_search(self, bar: ft.SearchBar, delay: float = 0) -> None:
        self._search_request += 1
        query = (bar.value or "").strip()
        if bar.view_trailing:
            # Keep the trailing control mounted when the search view opens.
            clear_button = bar.view_trailing[0]
            clear_button.opacity = 1 if bar.value else 0
            clear_button.disabled = not bar.value
        bar.controls = []
        bar.update()
        if len(query) >= 2:
            self.page.run_task(self._search_task, bar, query, self._search_request, delay)

    async def _search_task(
        self, bar: ft.SearchBar, query: str, request: int, delay: float
    ) -> None:
        if delay:
            await asyncio.sleep(delay)
        if request != self._search_request or bar is not self._search_bar:
            return
        palette = self._palette()

        async def show_loading() -> None:
            await asyncio.sleep(0.2)
            if request != self._search_request or bar is not self._search_bar:
                return
            ring_size = 24
            media = self.page.media
            safe_top = media.padding.top
            bottom_inset = max(media.padding.bottom, media.view_insets.bottom)
            visible_height = (self.page.height or 640) - safe_top - bottom_inset
            # Flet lays out suggestions after the header and its 1 px divider.
            top_padding = max(
                0, (visible_height - ring_size) / 2 - (bar.view_header_height or 0) - 1
            )
            bar.controls = [
                ft.Container(
                    alignment=ft.Alignment.CENTER,
                    padding=ft.Padding.only(top=top_padding),
                    content=ft.ProgressRing(
                        width=ring_size,
                        height=ring_size,
                        stroke_width=2,
                        color=palette.accent,
                        semantics_label="Searching cities",
                    ),
                )
            ]
            bar.update()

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
                leading=ft.Icon(ft.Icons.LOCATION_ON_OUTLINED, color=palette.accent),
                title=ft.Text(
                    location.name,
                    color=palette.text_primary,
                    weight=ft.FontWeight.W_600,
                ),
                subtitle=ft.Text(
                    ", ".join(filter(None, (location.region, location.country)))
                    or f"{location.latitude:.2f}, {location.longitude:.2f}",
                    color=palette.text_secondary,
                ),
                on_click=bind_selection(location),
            )
            for location in results
        ]
        if rows:
            card_contents: list[ft.Control] = []
            for row in rows:
                if card_contents:
                    card_contents.append(
                        ft.Container(
                            padding=ft.Padding.symmetric(horizontal=16),
                            content=ft.Divider(height=1, color=palette.divider),
                        )
                    )
                card_contents.append(row)
            content = ft.Container(
                bgcolor=palette.card_bg,
                border=ft.Border.all(1, palette.card_border),
                border_radius=24,
                clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                content=ft.Column(spacing=0, controls=card_contents),
            )
        else:
            content = ft.Text(message, color=palette.text_secondary)
        bar.controls = [
            ft.Container(padding=ft.Padding.all(16), content=content)
        ]
        bar.update()

    async def _load_location_task(self, location: Location, request: int) -> None:
        if self.weather is None:
            self.is_loading = True
            self.render()
        try:
            fresh = await fetch_weather(location)
            if request != self._weather_request:
                return
            self.weather = fresh
            self.error_message = None
            self.is_loading = False
            save_state(self.settings, self.weather)
            self.render()
        except NetworkError as exc:
            if request != self._weather_request:
                return
            self.is_loading = False
            if self.weather is None:
                self.error_message = str(exc)
                self.render()
            else:
                self._show_error_banner(str(exc))

    def _go_forecast(self) -> None:
        if self.weather is None:
            return
        self.route = "forecast"
        self._search_request += 1
        self._search_bar = None
        self.render()

    def _go_home(self) -> None:
        self.route = "home"
        self.render()

    def _on_forecast_tab_change(self, tab: str) -> None:
        self.forecast_tab = tab
        self.render()

    def _go_settings(self) -> None:
        self.route = "settings"
        self._search_request += 1
        self._search_bar = None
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
