"""Scan Overlay Module.
Manages the fullscreen popup overlay used during automation.
"""

import ctypes
from typing import Any, Optional, Union

import dearpygui.dearpygui as dpg
import win32api
import win32gui

from src.config import config


class ScanOverlay:
    """Manages the fullscreen popup overlay used during automation.
    Provides visual feedback and status updates while user input is blocked
    during the OCR scanning process.
    """

    def __init__(self, gui_parent: Any) -> None:
        """Initialize ScanOverlay.
        :param gui_parent: Reference to the main EndfieldGUI instance.
        """
        self.gui_parent = gui_parent
        self.is_active: bool = False
        self._saved_rect: Optional[tuple] = None

    def show(
        self,
        font_header: Optional[Union[int, str]] = None,
        font_status: Optional[Union[int, str]] = None,
    ) -> None:
        """Show the fullscreen overlay and prepare for automation.
        :param font_header: Optional font ID for header text.
        :param font_status: Optional font ID for status text (regular weight).
        """
        if self.is_active:
            return
        self.is_active = True
        try:
            hwnd = win32gui.FindWindow(None, "Elastic Goods OCR")
            if hwnd:
                self._saved_rect = win32gui.GetWindowRect(hwnd)
        except Exception:
            pass
        try:
            monitor_info = win32api.GetMonitorInfo(win32api.MonitorFromPoint((0, 0), 1))
            monitor_area = monitor_info["Monitor"]
            left, top, right, bottom = monitor_area
            screen_width = right - left
        except Exception:
            screen_width = ctypes.windll.user32.GetSystemMetrics(0)
            left, top = 0, 0
        overlay_height = config.OVERLAY_HEIGHT_PX
        dpg.configure_viewport(
            0,
            x_pos=left,
            y_pos=top,
            width=screen_width,
            height=overlay_height,
            decorated=False,
            always_on_top=True,
            min_width=0,
            min_height=0,
            max_width=30000,
            max_height=overlay_height,
        )
        if dpg.does_item_exist("PrimaryWindow"):
            dpg.hide_item("PrimaryWindow")
        if dpg.does_item_exist("OverlayUI"):
            dpg.show_item("OverlayUI")
            dpg.configure_item("OverlayUI", width=screen_width, height=overlay_height)
            dpg.set_item_pos("OverlayUI", [0, 0])
            if dpg.does_item_exist("OverlayStatus"):
                dpg.set_value("OverlayStatus", "INITIALIZING...")
            for i in range(1, 5):
                tag = f"OverlayHistory{i}"
                if dpg.does_item_exist(tag):
                    dpg.set_value(tag, "")
        else:
            with dpg.window(
                tag="OverlayUI",
                no_title_bar=True,
                no_move=True,
                no_resize=True,
                no_collapse=True,
                width=screen_width,
                height=overlay_height,
                pos=[0, 0],
            ):
                with dpg.theme() as overlay_theme:
                    with dpg.theme_component(dpg.mvAll):
                        dpg.add_theme_color(dpg.mvThemeCol_WindowBg, config.COLORS["obsidian"])
                        dpg.add_theme_color(dpg.mvThemeCol_Text, config.COLORS["white"])
                        dpg.add_theme_style(dpg.mvStyleVar_WindowPadding, 0, 0)
                        dpg.add_theme_style(dpg.mvStyleVar_WindowRounding, 0)
                        dpg.add_theme_style(dpg.mvStyleVar_WindowBorderSize, 0)
                        dpg.add_theme_style(dpg.mvStyleVar_ItemSpacing, 4, -4)
                        dpg.add_theme_style(dpg.mvStyleVar_FramePadding, 0, 0)
                dpg.bind_item_theme("OverlayUI", overlay_theme)
                with dpg.table(header_row=False, width=screen_width):
                    dpg.add_table_column(width_stretch=True)
                    dpg.add_table_column(width_fixed=True)
                    dpg.add_table_column(width_stretch=True)
                    with dpg.table_row():
                        dpg.add_text("")
                        with dpg.group(horizontal=True):
                            with dpg.group():
                                t1 = dpg.add_text(
                                    "SCAN IN PROGRESS",
                                    color=config.COLORS["yellow"],
                                )
                                dpg.add_text(
                                    "",
                                    tag="OverlayHistory1",
                                    color=(*config.COLORS["white"], 40),
                                )
                                dpg.add_text(
                                    "",
                                    tag="OverlayHistory2",
                                    color=(*config.COLORS["white"], 80),
                                )
                                dpg.add_text(
                                    "",
                                    tag="OverlayHistory3",
                                    color=(*config.COLORS["white"], 120),
                                )
                                dpg.add_text(
                                    "",
                                    tag="OverlayHistory4",
                                    color=(*config.COLORS["white"], 160),
                                )
                                dpg.add_text("INITIALIZING...", tag="OverlayStatus")
                                if font_header:
                                    dpg.bind_item_font(t1, font_header)
                                if font_status:
                                    for i in range(1, 5):
                                        dpg.bind_item_font(f"OverlayHistory{i}", font_status)
                                    dpg.bind_item_font("OverlayStatus", font_status)
                            dpg.add_spacer(width=80)
                            with dpg.group():
                                t2 = dpg.add_text(
                                    "USER INPUT BLOCKED",
                                    color=config.COLORS["critical"],
                                )
                                t3 = dpg.add_text(
                                    "HOLD ESC TO TERMINATE",
                                    color=config.COLORS["critical"],
                                )
                                if font_status:
                                    dpg.bind_item_font(t2, font_status)
                                    dpg.bind_item_font(t3, font_status)
                        dpg.add_text("")
        dpg.set_primary_window("OverlayUI", True)
        self.gui_parent._pending_win32_fix = True

    def update_status(self, status: str) -> None:
        """Update the status text on the overlay.
        :param status: New status message.
        """
        if dpg.does_item_exist("OverlayStatus"):
            new_status = status.upper()
            current_status = dpg.get_value("OverlayStatus")
            if new_status != current_status:
                if dpg.does_item_exist("OverlayHistory4"):
                    dpg.set_value("OverlayHistory1", dpg.get_value("OverlayHistory2"))
                    dpg.set_value("OverlayHistory2", dpg.get_value("OverlayHistory3"))
                    dpg.set_value("OverlayHistory3", dpg.get_value("OverlayHistory4"))
                    dpg.set_value("OverlayHistory4", current_status)
                dpg.set_value("OverlayStatus", new_status)

    def hide(self) -> None:
        """Hide the overlay and restore the main window state."""
        if not self.is_active:
            return
        self.is_active = False
        if dpg.does_item_exist("OverlayUI"):
            dpg.hide_item("OverlayUI")
        if self._saved_rect:
            x, y, x1, y1 = self._saved_rect
            target_h = round(config.VIEWPORT_HEIGHT * 1.25)
            self._saved_rect = (x, y, x1, y + target_h)
            rx, ry, rw, rh = x, y, x1 - x, target_h
        else:
            rx, ry, rw, rh = (
                100,
                100,
                config.VIEWPORT_WIDTH,
                config.VIEWPORT_HEIGHT * 2,
            )
        dpg.configure_viewport(
            0,
            x_pos=rx,
            y_pos=ry,
            width=rw,
            height=rh,
            decorated=True,
            always_on_top=False,
            resizable=True,
            min_width=config.MIN_VIEWPORT_WIDTH,
            min_height=config.MIN_VIEWPORT_HEIGHT,
            max_width=30000,
            max_height=30000,
        )
        if dpg.does_item_exist("PrimaryWindow"):
            dpg.show_item("PrimaryWindow")
            dpg.set_primary_window("PrimaryWindow", True)
        self.gui_parent._restore_rect = self._saved_rect
        self.gui_parent._pending_win32_restore = True
