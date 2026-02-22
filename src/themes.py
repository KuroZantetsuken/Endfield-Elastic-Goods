"""Theme Manager Module.
Centralized manager for Dear PyGui themes and styling.
"""

from typing import Dict, Union

import dearpygui.dearpygui as dpg

from src.config import config


class ThemeManager:
    """Centralized manager for Dear PyGui themes and styling.
    Handles creation and application of global themes (light/dark) and
    specialized component themes (buttons, status indicators).
    """

    def __init__(self) -> None:
        """Initialize ThemeManager and setup all themes."""
        self.colors = config.COLORS
        self.themes: Dict[str, Union[int, str]] = {}
        self.yellow_btn_theme: Union[int, str] = 0
        self.btn_theme: Union[int, str] = 0
        self.critical_btn_theme: Union[int, str] = 0
        self.status_theme: Union[int, str] = 0
        self.accent_text_theme: Union[int, str] = 0
        self.transparent_btn_theme: Union[int, str] = 0
        self.buy_btn_theme: Union[int, str] = 0
        self.sell_btn_theme: Union[int, str] = 0
        self.setup_themes()

    def _add_style_vars(self) -> None:
        """Helper to add predefined style variables to the current theme component."""
        for var_id, value in config.STYLE_VARS.items():
            if isinstance(value, tuple):
                dpg.add_theme_style(var_id, value[0], value[1], category=dpg.mvThemeCat_Core)
            else:
                dpg.add_theme_style(var_id, value, category=dpg.mvThemeCat_Core)

    def setup_themes(self) -> None:
        """Initialize all theme resources for the application."""
        colors = self.colors
        with dpg.theme() as light_theme:
            with dpg.theme_component(dpg.mvAll):
                dpg.add_theme_color(dpg.mvThemeCol_WindowBg, colors["white"])
                dpg.add_theme_color(dpg.mvThemeCol_ChildBg, colors["transparent"])
                dpg.add_theme_color(dpg.mvThemeCol_Border, (*colors["obsidian"], 30))
                dpg.add_theme_color(dpg.mvThemeCol_FrameBg, colors["slate"])
                dpg.add_theme_color(dpg.mvThemeCol_FrameBgHovered, colors["slate_hover"])
                dpg.add_theme_color(dpg.mvThemeCol_Text, colors["obsidian"])
                dpg.add_theme_color(dpg.mvThemeCol_Button, colors["yellow"])
                dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, colors["yellow_hover"])
                dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, colors["yellow_active"])
                dpg.add_theme_color(dpg.mvThemeCol_Header, (*colors["yellow"], 150))
                dpg.add_theme_color(dpg.mvThemeCol_HeaderHovered, (*colors["yellow"], 200))
                dpg.add_theme_color(dpg.mvThemeCol_HeaderActive, colors["yellow"])
                dpg.add_theme_color(dpg.mvThemeCol_Separator, (*colors["obsidian"], 20))
                dpg.add_theme_color(dpg.mvThemeCol_TableRowBg, colors["transparent"])
                dpg.add_theme_color(dpg.mvThemeCol_TableRowBgAlt, (*colors["slate"], 40))
                self._add_style_vars()
        with dpg.theme() as dark_theme:
            with dpg.theme_component(dpg.mvAll):
                dpg.add_theme_color(dpg.mvThemeCol_WindowBg, colors["obsidian"])
                dpg.add_theme_color(dpg.mvThemeCol_ChildBg, colors["transparent"])
                dpg.add_theme_color(dpg.mvThemeCol_Border, (*colors["white"], 30))
                dpg.add_theme_color(dpg.mvThemeCol_FrameBg, colors["obsidian"])
                dpg.add_theme_color(dpg.mvThemeCol_FrameBgHovered, colors["obsidian_hover"])
                dpg.add_theme_color(dpg.mvThemeCol_Text, colors["white"])
                dpg.add_theme_color(dpg.mvThemeCol_Button, colors["yellow"])
                dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, colors["yellow_hover"])
                dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, colors["yellow_active"])
                dpg.add_theme_color(dpg.mvThemeCol_Header, (*colors["yellow"], 150))
                dpg.add_theme_color(dpg.mvThemeCol_HeaderHovered, (*colors["yellow"], 200))
                dpg.add_theme_color(dpg.mvThemeCol_HeaderActive, colors["yellow"])
                dpg.add_theme_color(dpg.mvThemeCol_Separator, (*colors["white"], 20))
                dpg.add_theme_color(dpg.mvThemeCol_TableRowBg, colors["transparent"])
                dpg.add_theme_color(dpg.mvThemeCol_TableRowBgAlt, colors["obsidian"])
                self._add_style_vars()
        self.yellow_btn_theme = dpg.add_theme()
        with dpg.theme_component(dpg.mvButton, parent=self.yellow_btn_theme):
            dpg.add_theme_color(dpg.mvThemeCol_Text, colors["obsidian"])
            dpg.add_theme_color(dpg.mvThemeCol_Button, colors["yellow"])
            dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, colors["yellow_hover"])
            dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, colors["yellow_active"])
            dpg.add_theme_style(dpg.mvStyleVar_FramePadding, 20, 15)
        self.btn_theme = dpg.add_theme()
        with dpg.theme_component(dpg.mvButton, parent=self.btn_theme):
            dpg.add_theme_color(dpg.mvThemeCol_Text, colors["white"], tag="btn_text_color")
            dpg.add_theme_color(dpg.mvThemeCol_Button, colors["transparent"])
            dpg.add_theme_color(
                dpg.mvThemeCol_ButtonHovered,
                colors["btn_hover"],
                tag="btn_hover_color",
            )
            dpg.add_theme_color(
                dpg.mvThemeCol_ButtonActive,
                colors["btn_active"],
                tag="btn_active_color",
            )
        self.critical_btn_theme = dpg.add_theme()
        with dpg.theme_component(dpg.mvButton, parent=self.critical_btn_theme):
            dpg.add_theme_color(dpg.mvThemeCol_Text, colors["white"], tag="critical_btn_text_color")
            dpg.add_theme_color(dpg.mvThemeCol_Button, colors["critical"])
            dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, colors["critical_hover"])
            dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, colors["critical_active"])
        self.status_theme = dpg.add_theme()
        with dpg.theme_component(dpg.mvButton, parent=self.status_theme):
            dpg.add_theme_color(dpg.mvThemeCol_Button, colors["yellow"])
            dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, colors["yellow"])
            dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, colors["yellow"])
            dpg.add_theme_color(dpg.mvThemeCol_Text, colors["yellow"])
            dpg.add_theme_style(dpg.mvStyleVar_FrameRounding, 0)
            dpg.add_theme_style(dpg.mvStyleVar_FrameBorderSize, 0)
        self.accent_text_theme = dpg.add_theme()
        with dpg.theme_component(dpg.mvText, parent=self.accent_text_theme):
            dpg.add_theme_color(dpg.mvThemeCol_Text, colors["text_accent_dark"], tag="accent_text_color")
        self.transparent_btn_theme = dpg.add_theme()
        with dpg.theme_component(dpg.mvButton, parent=self.transparent_btn_theme):
            dpg.add_theme_color(dpg.mvThemeCol_Button, colors["transparent"])
            dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, colors["transparent"])
            dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, colors["transparent"])
            dpg.add_theme_style(dpg.mvStyleVar_FrameBorderSize, 0)
            dpg.add_theme_style(dpg.mvStyleVar_ButtonTextAlign, 0.5, 0.5)
        self.buy_btn_theme = dpg.add_theme()
        with dpg.theme_component(dpg.mvButton, parent=self.buy_btn_theme):
            dpg.add_theme_color(dpg.mvThemeCol_Button, colors["transparent"])
            dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, colors["transparent"])
            dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, colors["transparent"])
            dpg.add_theme_color(dpg.mvThemeCol_Text, colors["cyan"])
            dpg.add_theme_style(dpg.mvStyleVar_FrameBorderSize, 0)
            dpg.add_theme_style(dpg.mvStyleVar_ButtonTextAlign, 0.5, 0.5)
        self.sell_btn_theme = dpg.add_theme()
        with dpg.theme_component(dpg.mvButton, parent=self.sell_btn_theme):
            dpg.add_theme_color(dpg.mvThemeCol_Button, colors["transparent"])
            dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, colors["transparent"])
            dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, colors["transparent"])
            dpg.add_theme_color(dpg.mvThemeCol_Text, colors["pink"])
            dpg.add_theme_style(dpg.mvStyleVar_FrameBorderSize, 0)
            dpg.add_theme_style(dpg.mvStyleVar_ButtonTextAlign, 0.5, 0.5)
        self.themes = {"light": light_theme, "dark": dark_theme}

    def create_winner_theme(self, color: tuple = config.COLORS["pink"]) -> Union[int, str]:
        """Create a specialized theme for highlighting the best profit item.
        :param color: RGB or RGBA tuple.
        :return: The created theme ID.
        :rtype: Union[int, str]
        """
        win_theme = dpg.add_theme()
        with dpg.theme_component(dpg.mvButton, parent=win_theme):
            dpg.add_theme_color(dpg.mvThemeCol_Button, color)
            dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, color)
            dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, color)
            dpg.add_theme_color(dpg.mvThemeCol_Text, color)
        return win_theme
