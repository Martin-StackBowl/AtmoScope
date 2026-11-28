"""AtmoScope — Weather dashboard built with Flet and Open-Meteo."""

from __future__ import annotations

from typing import Optional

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
from ui.settings_dialog import build_settings_dialog
from ui.theme import ThemePalette, resolve_palette


class AtmoScopeApp:
    """Coordinates shared weather state, JSON persistence, navigation, and UI."""

    def __init__(self, page: ft.Page) -> None:
        self.page = page
        self.settings, self.weather = load_state()
        self.route: str = "home"  # "home" | "forecast"
        self.forecast_tab: str = "hourly"  # "hourly" | "daily"
        self.is_loading: bool = self.weather is None
        self.error_message: Optional[str] = None
        self.search_results: list[Location] = []
        self.search_query: str = ""

        if self.weather is not None:
            loc = self.weather.location
            self.search_query = (
                f"{loc.name}, {loc.country}" if loc.country else loc.name
            )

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
        palette = self._palette()
        self.page.show_dialog(
            ft.SnackBar(
                content=ft.Text(message, color=palette.error_text, size=13),
                bgcolor=palette.error_bg,
                show_close_icon=True,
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
        else:
            view_control = build_home_view(
                palette=palette,
                settings=self.settings,
                weather=self.weather,
                is_loading=self.is_loading,
                error_message=self.error_message,
                search_results=self.search_results,
                search_query=self.search_query,
                on_search_change=self._on_search_change,
                on_search=self._on_search,
                on_select_location=self._on_select_location,
                on_open_forecast=self._go_forecast,
                on_open_settings=self._open_settings,
                on_refresh=self._on_manual_refresh,
                on_retry=self._on_retry,
            )

        self._root_container.gradient = ft.LinearGradient(
            begin=ft.Alignment.TOP_CENTER,
            end=ft.Alignment.BOTTOM_CENTER,
            colors=[palette.bg_top, palette.bg_bottom],
        )
        self._root_container.content = view_control
        self.page.update()

    async def _initial_sync(self) -> None:
        """Launch sync: keep cached JSON if offline; update silently if online."""
        try:
            if self.weather is None:
                location = await detect_location_by_ip()
            else:
                location = self.weather.location

            fresh = await fetch_weather(location)
            self.weather = fresh
            self.error_message = None
            self.is_loading = False
            self.search_query = (
                f"{fresh.location.name}, {fresh.location.country}"
                if fresh.location.country
                else fresh.location.name
            )
            save_state(self.settings, self.weather)
        except NetworkError as exc:
            self.is_loading = False
            # Only show full-screen error on first run (no cached JSON yet)
            if self.weather is None:
                self.error_message = str(exc)
        self.render()

    async def _on_manual_refresh(self) -> None:
        """Pull-to-refresh handler shared by both Home and Forecast."""
        try:
            if self.weather is None:
                location = await detect_location_by_ip()
            else:
                location = self.weather.location

            fresh = await fetch_weather(location)
            self.weather = fresh
            self.error_message = None
            self.search_results = []
            save_state(self.settings, self.weather)
            self.render()
        except NetworkError as exc:
            if self.weather is None:
                self.error_message = str(exc)
                self.render()
            else:
                self._show_error_banner(str(exc))

    def _on_retry(self) -> None:
        self.is_loading = True
        self.error_message = None
        self.render()
        self.page.run_task(self._initial_sync)

    def _on_search_change(self, query: str) -> None:
        self.search_query = query

    def _on_search(self, query: str) -> None:
        self.search_query = query
        self.page.run_task(self._search_task, query)

    async def _search_task(self, query: str) -> None:
        cleaned = query.strip()
        if not cleaned:
            self.search_results = []
            self.render()
            return
        try:
            results = await search_locations(cleaned)
            if not results:
                self._show_error_banner(f"No cities found matching '{cleaned}'.")
            self.search_results = results
            self.render()
        except NetworkError as exc:
            self._show_error_banner(str(exc))

    def _on_select_location(self, location: Location) -> None:
        self.search_results = []
        self.search_query = (
            f"{location.name}, {location.country}"
            if location.country
            else location.name
        )
        self.page.run_task(self._load_location_task, location)

    async def _load_location_task(self, location: Location) -> None:
        if self.weather is None:
            self.is_loading = True
            self.render()
        try:
            fresh = await fetch_weather(location)
            self.weather = fresh
            self.error_message = None
            self.is_loading = False
            save_state(self.settings, self.weather)
            self.render()
        except NetworkError as exc:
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
        self.render()

    def _go_home(self) -> None:
        self.route = "home"
        self.render()

    def _on_forecast_tab_change(self, tab: str) -> None:
        self.forecast_tab = tab
        self.render()

    def _open_settings(self) -> None:
        dialog = build_settings_dialog(
            palette=self._palette(),
            settings=self.settings,
            on_change_appearance=self._change_appearance,
            on_change_unit=self._change_unit,
            on_close=self._close_settings,
        )
        self.page.show_dialog(dialog)

    def _close_settings(self) -> None:
        self.page.pop_dialog()

    def _change_appearance(self, appearance: str) -> None:
        self.settings.appearance = appearance
        save_state(self.settings, self.weather)
        self._apply_page_theme()
        self.page.pop_dialog()
        self.render()
        self._open_settings()

    def _change_unit(self, unit: str) -> None:
        self.settings.unit = unit
        save_state(self.settings, self.weather)
        self.page.pop_dialog()
        self.render()
        self._open_settings()


def main(page: ft.Page) -> None:
    """Configure window/page properties and launch AtmoScope."""
    page.title = "AtmoScope"
    page.padding = 0
    page.window.icon = "icon.png"
    page.window.width = 412
    page.window.height = 860
    page.window.min_width = 360
    page.window.min_height = 640
    AtmoScopeApp(page)


if __name__ == "__main__":
    ft.run(main, assets_dir="assets")
