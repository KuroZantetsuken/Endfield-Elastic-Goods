"""User Interface Module.
Contains the main UI manager, theme definitions, overlay window logic,
and the painter helper for the Endfield Elastic Goods Scanner.
"""

import ctypes
import os
import queue
import threading
import time
from ctypes import wintypes
from typing import Any, Dict, List, Optional, Tuple, Union

import dearpygui.dearpygui as dpg
import win32api
import win32con
import win32gui
import win32ui

from src.automation import AutomationController
from src.config import config
from src.overlay import ScanOverlay
from src.painter import HUDPainter
from src.themes import ThemeManager
from src.utils import get_system_theme, is_admin, logger, resource_path, save_image


class EndfieldGUI:
    """Main GUI class for the Endfield Elastic Goods Scanner.
    This class manages the application lifecycle, UI layout, automation
    threading, and inter-process communication via message queues.
    """

    def __init__(self, theme_override: Optional[str] = None) -> None:
        """Initialize EndfieldGUI.
        :param theme_override: Optional theme ('light' or 'dark') to bypass system theme.
        """
        dpg.create_context()
        self.controller: Optional[AutomationController] = None
        self.message_queue: queue.Queue = queue.Queue()
        self.item_queue: queue.Queue = queue.Queue()
        self.is_running: bool = False
        self._row_items: Dict[int, Any] = {}
        self._owned_row_items: Dict[int, Any] = {}
        self.font_title: Optional[Union[int, str]] = None
        self.font_digit_data: Optional[Union[int, str]] = None
        self.font_digit_data_bold: Optional[Union[int, str]] = None
        self.font_alpha_tiny: Optional[Union[int, str]] = None
        self.font_alpha_data: Optional[Union[int, str]] = None
        self.font_alpha_data_bold: Optional[Union[int, str]] = None
        self.font_alpha_table_header: Optional[Union[int, str]] = None
        self.font_alpha_header: Optional[Union[int, str]] = None
        self.admin_status: bool = is_admin()
        self.current_theme: str = theme_override if theme_override else get_system_theme()
        self.theme_manager: ThemeManager = ThemeManager()
        self.painter: HUDPainter = HUDPainter()
        self.overlay: Optional[ScanOverlay] = None
        self.start_time: float = time.time()
        self._all_items: List[Dict[str, Any]] = []
        self._highlighted: bool = False
        self._winner_index: int = -1
        self._best_buy_index: int = -1
        self._tiered_suggestions: Optional[Dict[str, Optional[Dict[str, Any]]]] = None
        self._pending_win32_fix: bool = False
        self._pending_win32_restore: bool = False
        self._restore_rect: Optional[tuple] = None

    def capture_snapshot(self) -> None:
        """Capture a visual snapshot of the current GUI state and save to disk."""
        try:
            from datetime import datetime

            import cv2
            import numpy as np

            hwnd = win32gui.FindWindow(None, "Elastic Goods OCR")
            if not hwnd:
                return
            try:
                win32gui.SetForegroundWindow(hwnd)
            except Exception:
                pass
            time.sleep(1.0)
            rect = win32gui.GetWindowRect(hwnd)
            x, y, x1, y1 = rect
            w, h = x1 - x, y1 - y
            hwindc = win32gui.GetWindowDC(hwnd)
            srcdc = win32ui.CreateDCFromHandle(hwindc)
            memdc = srcdc.CreateCompatibleDC()
            bmp = win32ui.CreateBitmap()
            bmp.CreateCompatibleBitmap(srcdc, w, h)
            memdc.SelectObject(bmp)
            result = ctypes.windll.user32.PrintWindow(hwnd, memdc.GetSafeHdc(), 2)
            if result == 0:
                memdc.BitBlt((0, 0), (w, h), srcdc, (0, 0), win32con.SRCCOPY)
            signed_ints_array = bmp.GetBitmapBits(True)
            img = np.frombuffer(signed_ints_array, dtype="uint8")
            img.shape = (h, w, 4)
            srcdc.DeleteDC()
            memdc.DeleteDC()
            win32gui.ReleaseDC(hwnd, hwindc)
            win32gui.DeleteObject(bmp.GetHandle())
            img_bgr = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"snapshot_{self.current_theme}_{timestamp}.png"
            path = save_image(img_bgr, filename, "logs")
            if path:
                logger.info(f"Snapshot saved: {path}")
        except Exception as e:
            logger.error(f"Snapshot failed: {e}")

    def on_status(self, msg: str) -> None:
        """Callback for automation status updates.
        :param msg: The status message string.
        """
        self.message_queue.put(msg)
        if self.overlay:
            self.overlay.update_status(msg)

    def on_item(self, item_data: Dict[str, Any]) -> None:
        """Callback for newly scanned item data.
        :param item_data: Dictionary containing item price information.
        """
        self.item_queue.put(item_data)

    def on_finished(self) -> None:
        """Callback for automation completion."""
        logger.info("Automation sequence complete.")
        self.is_running = False
        self.message_queue.put("STOPPED")
        if self.controller and self.controller.state:
            self._tiered_suggestions = self.controller.state.tiered_suggestions
        if self.overlay:
            self.overlay.hide()

    def start_automation(self) -> None:
        """Initialize and start the automation controller in a background thread."""
        if self.is_running:
            return
        logger.info("Initiating automation sequence...")
        self._all_items, self._row_items, self._owned_row_items = [], {}, {}
        self._tiered_suggestions = None
        self._highlighted = False
        self._winner_index = -1
        self._best_buy_index = -1
        if dpg.does_item_exist("suggestion_group"):
            dpg.hide_item("suggestion_group")
        self._reset_items_table()
        if not self.overlay:
            self.overlay = ScanOverlay(self)
        try:
            if dpg.does_item_exist("PrimaryWindow"):
                self.overlay.show(font_header=self.font_alpha_header, font_status=self.font_alpha_data)
        except Exception:
            pass
        self.is_running = True
        self.controller = AutomationController(
            status_callback=self.on_status,
            item_callback=self.on_item,
            finished_callback=self.on_finished,
        )
        threading.Thread(target=self.controller.start, daemon=True).start()

    def setup_fonts(self) -> None:
        """Load and register all application fonts."""
        font_path_digit_reg = resource_path("fonts/Novecento sans Normal Regular.ttf")
        font_path_digit_bold = resource_path("fonts/Novecento sans Normal Bold.ttf")
        font_path_alpha = resource_path("fonts/NotoSans-Regular.ttf")
        font_path_alpha_bold = resource_path("fonts/NotoSans-Bold.ttf")
        with dpg.font_registry():
            if os.path.exists(font_path_digit_reg):
                self.font_digit_data = dpg.add_font(font_path_digit_reg, 20)
            if os.path.exists(font_path_digit_bold):
                self.font_title = dpg.add_font(font_path_digit_bold, 28)
                self.font_digit_data_bold = dpg.add_font(font_path_digit_bold, 20)
            if os.path.exists(font_path_alpha):
                self.font_alpha_tiny = dpg.add_font(font_path_alpha, 11)
                self.font_alpha_data = dpg.add_font(font_path_alpha, 20)
            if os.path.exists(font_path_alpha_bold):
                self.font_alpha_data_bold = dpg.add_font(font_path_alpha_bold, 20)
                self.font_alpha_table_header = dpg.add_font(font_path_alpha_bold, 18)
                self.font_alpha_header = dpg.add_font(font_path_alpha_bold, 28)

    def toggle_theme(self) -> None:
        """Switch between light and dark themes and re-apply styling."""
        self.current_theme = "dark" if self.current_theme == "light" else "light"
        logger.info(f"Theme set to {self.current_theme}.")
        self.apply_theme()

    def apply_theme(self) -> None:
        """Apply the current theme to all UI elements."""
        theme = self.theme_manager.themes.get(self.current_theme)
        if theme:
            dpg.bind_theme(theme)
            is_light = self.current_theme == "light"
            text_color = config.COLORS["obsidian"] if is_light else config.COLORS["white"]
            text_accent_color = config.COLORS["text_accent_light"] if is_light else config.COLORS["text_accent_dark"]
            accent_color = config.COLORS["accent_light"] if is_light else config.COLORS["accent_dark"]
            for item in [
                "btn_text_color",
                "btn_hover_color",
                "btn_active_color",
                "critical_btn_text_color",
            ]:
                if dpg.does_item_exist(item):
                    val = text_color if "text" in item else (*text_color, 40 if "hover" in item else 80)
                    dpg.configure_item(item, value=val)
            if dpg.does_item_exist("main_title"):
                dpg.configure_item("main_title", color=text_color)
            if dpg.does_item_exist("status_text"):
                dpg.configure_item("status_text", color=text_color)
            if dpg.does_item_exist("theme_toggle"):
                dpg.configure_item("theme_toggle", label=f"THEME: {self.current_theme.upper()}")
            accent_ids = [
                "accent_subtitle",
                "accent_control_panel",
            ]
            for aid in accent_ids:
                if dpg.does_item_exist(aid):
                    dpg.configure_item(aid, color=text_accent_color)
            for rows in [self._row_items, self._owned_row_items]:
                for idx, tags in rows.items():
                    for t in tags.get("text_items", []):
                        dpg.configure_item(t, color=text_color)
                    pt, pv = tags.get("profit_text"), tags.get("profit_val")
                    if pt:
                        pc = text_color
                        if pv is not None:
                            if self._highlighted and idx == self._winner_index and rows == self._row_items:
                                pc = config.COLORS["pink"]
                            elif rows == self._owned_row_items and pv >= config.TIER_B_PROFIT_MIN:
                                pc = config.COLORS["pink"]
                        dpg.configure_item(pt, color=pc)
                    if self._highlighted and idx == self._best_buy_index and rows == self._row_items:
                        if len(tags["text_items"]) > 1:
                            dpg.configure_item(tags["text_items"][1], color=config.COLORS["cyan"])
                    sb = tags.get("status_btn")
                    if sb and dpg.does_item_exist(sb):
                        theme_to_bind = self.theme_manager.status_theme
                        if self._highlighted:
                            if idx == self._winner_index and rows == self._row_items:
                                theme_to_bind = self.theme_manager.create_winner_theme(config.COLORS["pink"])
                            elif idx == self._best_buy_index and rows == self._row_items:
                                theme_to_bind = self.theme_manager.create_winner_theme(config.COLORS["cyan"])
                            elif rows == self._owned_row_items and pv >= config.TIER_B_PROFIT_MIN:
                                theme_to_bind = self.theme_manager.create_winner_theme(config.COLORS["pink"])
                        dpg.bind_item_theme(sb, theme_to_bind)
            for table in ["items_table", "owned_items_table"]:
                if dpg.does_item_exist(table):
                    with dpg.theme() as t_theme:
                        with dpg.theme_component(dpg.mvTable):
                            dpg.add_theme_color(dpg.mvThemeCol_TableHeaderBg, accent_color)
                            dpg.add_theme_color(dpg.mvThemeCol_Text, text_color)
                            dpg.add_theme_style(dpg.mvStyleVar_CellPadding, 8, 8)
                            dpg.add_theme_style(dpg.mvStyleVar_ScrollbarSize, 0)
                    dpg.bind_item_theme(table, t_theme)
                    if self.font_alpha_table_header:
                        dpg.bind_item_font(table, self.font_alpha_table_header)
            self._update_titlebar(is_light)
            self.draw_decorations()

    def _update_titlebar(self, is_light: bool) -> None:
        """Apply Win32 API calls to style the window titlebar.
        :param is_light: True if the light theme is active.
        """
        try:
            hwnd = ctypes.windll.user32.FindWindowW(None, "Elastic Goods OCR")
            if hwnd:
                v = ctypes.c_int(0 if is_light else 1)
                ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(v), ctypes.sizeof(v))
                ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 19, ctypes.byref(v), ctypes.sizeof(v))
                bc, tc = (
                    (ctypes.c_int(0x00F5F5F5), ctypes.c_int(0x001A1A1A))
                    if is_light
                    else (ctypes.c_int(0x001A1A1A), ctypes.c_int(0x00F5F5F5))
                )
                ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(bc), ctypes.sizeof(bc))
                ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 36, ctypes.byref(tc), ctypes.sizeof(tc))
        except Exception:
            pass

    def draw_decorations(self) -> None:
        """Invoke the HUDPainter to refresh background decorations."""
        self.painter.draw_decorations(self.current_theme)

    def _setup_window(self) -> None:
        """Configure DPI awareness and create the application viewport."""
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass
        ipath = resource_path("icos/app.ico")
        dpg.create_viewport(
            title="Elastic Goods OCR",
            width=config.VIEWPORT_WIDTH,
            height=config.VIEWPORT_HEIGHT,
            resizable=True,
            small_icon=ipath if os.path.exists(ipath) else "",
            large_icon=ipath if os.path.exists(ipath) else "",
        )
        dpg.set_viewport_min_width(config.MIN_VIEWPORT_WIDTH)
        dpg.set_viewport_min_height(config.MIN_VIEWPORT_HEIGHT)

    def _build_ui(self) -> None:
        """Construct the main user interface layout."""
        with dpg.window(tag="PrimaryWindow"):
            with dpg.group(indent=config.HUD_MARGIN + 10):
                dpg.add_spacer(height=8)
                t = dpg.add_text("ENDFIELD // ELASTIC GOODS", tag="main_title")
                if self.font_title:
                    dpg.bind_item_font(t, self.font_title)
                dpg.add_text("AUTOMATED PROFIT CALCULATOR", tag="accent_subtitle")
                dpg.bind_item_theme(dpg.last_item(), self.theme_manager.accent_text_theme)
                if self.font_alpha_tiny:
                    dpg.bind_item_font(dpg.last_item(), self.font_alpha_tiny)
            dpg.add_separator()
            with dpg.group(indent=config.HUD_MARGIN + 10):
                dpg.add_text("CONTROLS", tag="accent_control_panel")
                dpg.bind_item_theme(dpg.last_item(), self.theme_manager.accent_text_theme)
                if self.font_alpha_tiny:
                    dpg.bind_item_font(dpg.last_item(), self.font_alpha_tiny)
                dpg.add_spacer(height=8)
                if not self.admin_status:
                    btn = dpg.add_button(
                        label="[ X ] ADMIN MISSING",
                        callback=lambda: dpg.stop_dearpygui(),
                        width=324,
                        height=100,
                        tag="hero_execute_btn",
                    )
                    dpg.bind_item_theme(btn, self.theme_manager.critical_btn_theme)
                else:
                    btn = dpg.add_button(
                        label="[ > ] START SCAN",
                        callback=self.start_automation,
                        width=324,
                        height=100,
                        tag="hero_execute_btn",
                    )
                    dpg.bind_item_theme(btn, self.theme_manager.yellow_btn_theme)
                if self.font_title:
                    dpg.bind_item_font(btn, self.font_title)
                dpg.add_spacer(height=8)
                with dpg.group(horizontal=True):
                    bt = dpg.add_button(
                        label=f"THEME: {self.current_theme.upper()}",
                        tag="theme_toggle",
                        callback=self.toggle_theme,
                    )
                    dpg.bind_item_theme(bt, self.theme_manager.btn_theme)
                    if self.font_alpha_tiny:
                        dpg.bind_item_font(bt, self.font_alpha_tiny)
                    dpg.add_text("IDLE", tag="status_text")
                    dpg.bind_item_theme(dpg.last_item(), self.theme_manager.accent_text_theme)
                    if self.font_alpha_tiny:
                        dpg.bind_item_font(dpg.last_item(), self.font_alpha_tiny)
            dpg.add_separator()
            with dpg.group(tag="suggestion_group", show=False, indent=config.HUD_MARGIN + 10):
                dpg.add_text("SUGGESTION", color=config.COLORS["text_accent_dark"])
                if self.font_alpha_tiny:
                    dpg.bind_item_font(dpg.last_item(), self.font_alpha_tiny)
                with dpg.table(
                    header_row=False,
                    borders_innerH=False,
                    borders_outerH=False,
                    borders_innerV=True,
                    borders_outerV=False,
                    policy=dpg.mvTable_SizingStretchProp,
                ):
                    dpg.add_table_column(width_stretch=True, init_width_or_weight=1.0)
                    dpg.add_table_column(width_stretch=True, init_width_or_weight=1.0)
                    dpg.add_table_column(width_stretch=True, init_width_or_weight=1.0)
                    with dpg.table_row():
                        with dpg.theme() as tight_spacing_theme:
                            with dpg.theme_component(dpg.mvAll):
                                dpg.add_theme_style(dpg.mvStyleVar_ItemSpacing, 4, -4)
                        with dpg.group(horizontal=False):
                            with dpg.group(horizontal=True):
                                dpg.add_button(
                                    label="320/960",
                                    width=-1,
                                )
                                dpg.bind_item_theme(
                                    dpg.last_item(),
                                    self.theme_manager.transparent_btn_theme,
                                )
                                if self.font_digit_data:
                                    dpg.bind_item_font(dpg.last_item(), self.font_digit_data)
                            with dpg.group(horizontal=False):
                                dpg.bind_item_theme(dpg.last_item(), tight_spacing_theme)
                                with dpg.group(horizontal=True):
                                    dpg.add_button(
                                        label="...",
                                        tag="sugg_act_low_1",
                                        width=-1,
                                    )
                                    dpg.bind_item_theme(
                                        "sugg_act_low_1",
                                        self.theme_manager.transparent_btn_theme,
                                    )
                                    if self.font_alpha_header:
                                        dpg.bind_item_font(dpg.last_item(), self.font_alpha_header)
                                with dpg.group(horizontal=True):
                                    dpg.add_button(
                                        label="",
                                        tag="sugg_act_low_2",
                                        width=-1,
                                    )
                                    dpg.bind_item_theme(
                                        "sugg_act_low_2",
                                        self.theme_manager.transparent_btn_theme,
                                    )
                                    if self.font_alpha_data:
                                        dpg.bind_item_font(dpg.last_item(), self.font_alpha_data)
                        with dpg.group(horizontal=False):
                            with dpg.group(horizontal=True):
                                dpg.add_button(
                                    label="640/960",
                                    width=-1,
                                )
                                dpg.bind_item_theme(
                                    dpg.last_item(),
                                    self.theme_manager.transparent_btn_theme,
                                )
                                if self.font_digit_data:
                                    dpg.bind_item_font(dpg.last_item(), self.font_digit_data)
                            with dpg.group(horizontal=False):
                                dpg.bind_item_theme(dpg.last_item(), tight_spacing_theme)
                                with dpg.group(horizontal=True):
                                    dpg.add_button(
                                        label="...",
                                        tag="sugg_act_med_1",
                                        width=-1,
                                    )
                                    dpg.bind_item_theme(
                                        "sugg_act_med_1",
                                        self.theme_manager.transparent_btn_theme,
                                    )
                                    if self.font_alpha_header:
                                        dpg.bind_item_font(dpg.last_item(), self.font_alpha_header)
                                with dpg.group(horizontal=True):
                                    dpg.add_button(
                                        label="",
                                        tag="sugg_act_med_2",
                                        width=-1,
                                    )
                                    dpg.bind_item_theme(
                                        "sugg_act_med_2",
                                        self.theme_manager.transparent_btn_theme,
                                    )
                                    if self.font_alpha_data:
                                        dpg.bind_item_font(dpg.last_item(), self.font_alpha_data)
                        with dpg.group(horizontal=False):
                            with dpg.group(horizontal=True):
                                dpg.add_button(
                                    label="960/960",
                                    width=-1,
                                )
                                dpg.bind_item_theme(
                                    dpg.last_item(),
                                    self.theme_manager.transparent_btn_theme,
                                )
                                if self.font_digit_data:
                                    dpg.bind_item_font(dpg.last_item(), self.font_digit_data)
                            with dpg.group(horizontal=False):
                                dpg.bind_item_theme(dpg.last_item(), tight_spacing_theme)
                                with dpg.group(horizontal=True):
                                    dpg.add_button(
                                        label="...",
                                        tag="sugg_act_high_1",
                                        width=-1,
                                    )
                                    dpg.bind_item_theme(
                                        "sugg_act_high_1",
                                        self.theme_manager.transparent_btn_theme,
                                    )
                                    if self.font_alpha_header:
                                        dpg.bind_item_font(dpg.last_item(), self.font_alpha_header)
                                with dpg.group(horizontal=True):
                                    dpg.add_button(
                                        label="",
                                        tag="sugg_act_high_2",
                                        width=-1,
                                    )
                                    dpg.bind_item_theme(
                                        "sugg_act_high_2",
                                        self.theme_manager.transparent_btn_theme,
                                    )
                                    if self.font_alpha_data:
                                        dpg.bind_item_font(dpg.last_item(), self.font_alpha_data)
            dpg.add_separator(tag="suggestion_separator", show=False)
            with dpg.child_window(border=False, width=-1, height=-1, no_scrollbar=True):
                with dpg.group(tag="owned_section", show=False):
                    dpg.add_text("OWNED", tag="accent_owned_header", indent=config.HUD_MARGIN + 10)
                    dpg.bind_item_theme(dpg.last_item(), self.theme_manager.accent_text_theme)
                    if self.font_alpha_tiny:
                        dpg.bind_item_font(dpg.last_item(), self.font_alpha_tiny)
                    with dpg.table(
                        header_row=True,
                        tag="owned_items_table",
                        freeze_rows=1,
                        borders_innerH=False,
                        borders_outerH=False,
                        borders_innerV=False,
                        borders_outerV=False,
                        policy=dpg.mvTable_SizingStretchProp,
                        pad_outerX=True,
                    ):
                        dpg.add_table_column(label="      ID", width_fixed=True, init_width_or_weight=40)
                        dpg.add_table_column(label="LOCAL", width_stretch=True, init_width_or_weight=1.0)
                        dpg.add_table_column(label="FRIEND", width_stretch=True, init_width_or_weight=1.0)
                        dpg.add_table_column(label="PROFIT", width_stretch=True, init_width_or_weight=1.0)
                    dpg.add_spacer(height=8)
                    dpg.add_separator()
                    dpg.add_spacer(height=8)
                dpg.add_text("MARKET", tag="accent_market_header", indent=config.HUD_MARGIN + 10)
                dpg.bind_item_theme(dpg.last_item(), self.theme_manager.accent_text_theme)
                if self.font_alpha_tiny:
                    dpg.bind_item_font(dpg.last_item(), self.font_alpha_tiny)
                with dpg.table(
                    header_row=True,
                    tag="items_table",
                    freeze_rows=1,
                    borders_innerH=False,
                    borders_outerH=False,
                    borders_innerV=False,
                    borders_outerV=False,
                    scrollY=True,
                    height=-1,
                    policy=dpg.mvTable_SizingStretchProp,
                    pad_outerX=True,
                ):
                    dpg.add_table_column(label="      ID", width_fixed=True, init_width_or_weight=40)
                    dpg.add_table_column(label="LOCAL", width_stretch=True, init_width_or_weight=1.0)
                    dpg.add_table_column(label="FRIEND", width_stretch=True, init_width_or_weight=1.0)
                    dpg.add_table_column(label="PROFIT", width_stretch=True, init_width_or_weight=1.0)
        dpg.set_primary_window("PrimaryWindow", True)
        dpg.configure_item("PrimaryWindow", no_scrollbar=True)

    def _setup_callbacks(self) -> None:
        """Initialize all DPG global callbacks."""
        dpg.set_viewport_resize_callback(lambda: self.draw_decorations())
        dpg.set_frame_callback(5, lambda: self.draw_decorations())

    def _initialize_gui(self) -> None:
        """Common GUI initialization sequence."""
        self._setup_window()
        self.setup_fonts()
        self._build_ui()
        self.apply_theme()
        self._setup_callbacks()
        dpg.setup_dearpygui()
        dpg.show_viewport()
        self._update_titlebar(self.current_theme == "light")
        self.draw_decorations()

    def _reset_items_table(self) -> None:
        """Clear and recreate the items table columns."""
        if dpg.does_item_exist("owned_section"):
            dpg.hide_item("owned_section")
        for table in ["items_table", "owned_items_table"]:
            if dpg.does_item_exist(table):
                dpg.delete_item(table, children_only=True)
                dpg.add_table_column(
                    label="      ID",
                    width_fixed=True,
                    init_width_or_weight=80,
                    parent=table,
                )
                dpg.add_table_column(
                    label="LOCAL",
                    width_stretch=True,
                    init_width_or_weight=1.0,
                    parent=table,
                )
                dpg.add_table_column(
                    label="FRIEND",
                    width_stretch=True,
                    init_width_or_weight=1.0,
                    parent=table,
                )
                dpg.add_table_column(
                    label="PROFIT",
                    width_stretch=True,
                    init_width_or_weight=1.0,
                    parent=table,
                )

    def run(self) -> None:
        """Main entry point to start the GUI application."""
        self._initialize_gui()
        while dpg.is_dearpygui_running():
            self._handle_ui_events()
            dpg.render_dearpygui_frame()
            time.sleep(config.DELAY_SHORT)
        dpg.destroy_context()

    def _handle_ui_events(self) -> None:
        """Process recurring UI tasks and inter-thread messages."""
        if self._pending_win32_fix:
            self._apply_win32_overlay_fix()
        if self._pending_win32_restore:
            self._apply_win32_restore()
        self._process_status_messages()
        self._process_new_items()
        self._update_automation_results()
        if self._tiered_suggestions and dpg.does_item_exist("suggestion_group"):
            if not dpg.is_item_shown("suggestion_group"):
                dpg.show_item("suggestion_group")
                if dpg.does_item_exist("suggestion_separator"):
                    dpg.show_item("suggestion_separator")
            for tier, tag_suffix in [
                ("320", "low"),
                ("640", "med"),
                ("960", "high"),
            ]:
                sugg = self._tiered_suggestions.get(tier)
                tag_1 = f"sugg_act_{tag_suffix}_1"
                tag_2 = f"sugg_act_{tag_suffix}_2"
                if not dpg.does_item_exist(tag_1):
                    continue
                if sugg:
                    atype = sugg.get("action_type", "TRADE")
                    if atype == "BUY":
                        atype = "STOCK"
                    idx = sugg.get("index", -1) + 1
                    line1 = atype
                    line2 = f"ITEM #{idx}"
                    if atype == "SELL":
                        dpg.bind_item_theme(tag_1, self.theme_manager.sell_btn_theme)
                    else:
                        dpg.bind_item_theme(tag_1, self.theme_manager.buy_btn_theme)
                    dpg.configure_item(tag_1, label=line1)
                    if self.font_alpha_data_bold:
                        dpg.bind_item_font(tag_1, self.font_alpha_data_bold)
                    dpg.configure_item(tag_2, label=line2)
                    dpg.bind_item_theme(tag_2, self.theme_manager.transparent_btn_theme)
                    if self.font_alpha_data:
                        dpg.bind_item_font(tag_2, self.font_alpha_data)
                else:
                    dpg.configure_item(tag_1, label="WAIT")
                    dpg.bind_item_theme(tag_1, self.theme_manager.transparent_btn_theme)
                    if self.font_alpha_data_bold:
                        dpg.bind_item_font(tag_1, self.font_alpha_data_bold)
                    dpg.configure_item(tag_2, label="")

    def _apply_win32_overlay_fix(self) -> None:
        """Apply Win32 window styles to enable the fullscreen overlay mode."""
        self._pending_win32_fix = False
        try:
            hwnd = win32gui.FindWindow(None, "Elastic Goods OCR")
            if not hwnd:
                return
            self._restore_rect = win32gui.GetWindowRect(hwnd)
            m_info = win32api.GetMonitorInfo(win32api.MonitorFromPoint((0, 0), 1))["Monitor"]
            left, top, right, bottom = m_info
            width, height = right - left, config.OVERLAY_HEIGHT_PX
            win32gui.SetWindowLong(
                hwnd,
                win32con.GWL_STYLE,
                0x80000000 | 0x10000000 | 0x04000000 | 0x02000000,
            )
            win32gui.SetWindowLong(
                hwnd,
                win32con.GWL_EXSTYLE,
                win32con.WS_EX_TOPMOST | win32con.WS_EX_TOOLWINDOW,
            )
            win32gui.SetWindowPos(
                hwnd,
                win32con.HWND_TOPMOST,
                left,
                top,
                width,
                height,
                win32con.SWP_FRAMECHANGED | win32con.SWP_SHOWWINDOW | win32con.SWP_NOCOPYBITS,
            )
            time.sleep(config.DELAY_OVERLAY_TRANSITION)
            rect = wintypes.RECT()
            ctypes.windll.dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(rect), ctypes.sizeof(rect))
            win32gui.SetWindowPos(
                hwnd,
                win32con.HWND_TOPMOST,
                left + (left - rect.left),
                top + (top - rect.top),
                width,
                height,
                win32con.SWP_FRAMECHANGED | win32con.SWP_NOCOPYBITS,
            )
            dpg.set_primary_window("OverlayUI", True)
            dpg.configure_item("OverlayUI", width=width, height=height)
        except Exception as e:
            logger.error(f"WIN32_FIX failed: {e}")

    def _apply_win32_restore(self) -> None:
        """Restore standard window styles after automation completes."""
        self._pending_win32_restore = False
        try:
            hwnd = win32gui.FindWindow(None, "Elastic Goods OCR")
            if not hwnd:
                return
            win32gui.SetWindowLong(
                hwnd,
                win32con.GWL_STYLE,
                0x00CF0000 | 0x10000000 | 0x04000000 | 0x02000000,
            )
            win32gui.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, 0x00040000)
            if self._restore_rect:
                x, y, x1, y1 = self._restore_rect
                w, h = x1 - x, y1 - y
                win32gui.SetWindowPos(
                    hwnd,
                    win32con.HWND_NOTOPMOST,
                    0,
                    0,
                    0,
                    0,
                    win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_FRAMECHANGED,
                )
                dpg.configure_viewport(0, x_pos=x, y_pos=y, width=w, height=h)
                self._restore_rect = None
            else:
                win32gui.SetWindowPos(
                    hwnd,
                    win32con.HWND_NOTOPMOST,
                    0,
                    0,
                    0,
                    0,
                    0x0002 | 0x0001 | 0x0020 | 0x0040,
                )
            self._update_titlebar(self.current_theme == "light")
            self.draw_decorations()
        except Exception as e:
            logger.error(f"WIN32_RESTORE failed: {e}")

    def _process_status_messages(self) -> None:
        """Update the status text widget from the message queue."""
        try:
            while not self.message_queue.empty():
                dpg.set_value("status_text", self.message_queue.get_nowait().upper())
        except Exception:
            pass

    def _process_new_items(self) -> None:
        """Retrieve and display newly scanned items from the item queue."""
        if self.item_queue.empty():
            return
        try:
            items = []
            while not self.item_queue.empty():
                items.append(self.item_queue.get_nowait())
            self._all_items.extend(items)
            text_color = (26, 26, 26) if self.current_theme == "light" else (245, 245, 245)
            for itm in items:
                self._add_table_row(itm, text_color)
                if itm.get("is_owned") and dpg.does_item_exist("owned_section"):
                    if not dpg.is_item_shown("owned_section"):
                        dpg.show_item("owned_section")
        except Exception:
            pass

    def _add_table_row(self, item: Dict[str, Any], text_color: Tuple[int, ...]) -> None:
        """Append a new row to the scan results table.
        :param item: Data dictionary for the row.
        :param text_color: Active theme text color.
        """
        idx, prof, is_owned = item["index"], item["profit"], item.get("is_owned", False)
        tags = {"text_items": [], "status_btn": 0, "profit_text": 0, "profit_val": prof}
        table_tag = "owned_items_table" if is_owned else "items_table"
        with dpg.table_row(parent=table_tag):
            with dpg.group(horizontal=True):
                dpg.add_spacer(width=4)
                with dpg.group():
                    dpg.add_spacer(height=2)
                    btn_tag = f"{'owned_' if is_owned else ''}status_line_{idx}"
                    tags["status_btn"] = dpg.add_button(label="", width=4, height=20, tag=btn_tag)
                    dpg.bind_item_theme(tags["status_btn"], self.theme_manager.status_theme)
                dpg.add_spacer(width=2)
                tidx = dpg.add_text(f"{idx:02d}", color=text_color)
                tags["text_items"].append(tidx)
                if self.font_digit_data:
                    dpg.bind_item_font(tidx, self.font_digit_data)
            for key in ["my_price", "friend_price"]:
                val = str(item[key] if item[key] is not None else "---")
                t = dpg.add_text(val, color=text_color)
                tags["text_items"].append(t)
                if self.font_digit_data:
                    dpg.bind_item_font(t, self.font_digit_data)
            pc = text_color
            if is_owned and prof is not None and prof >= config.TIER_B_PROFIT_MIN:
                pc = config.COLORS["pink"]
            val_str = f"{prof:+d}" if (prof is not None and prof != 0) else ("0" if prof == 0 else "---")
            tp = dpg.add_text(val_str, color=pc)
            tags["profit_text"] = tp
            if self.font_digit_data:
                dpg.bind_item_font(tp, self.font_digit_data)
            if is_owned and prof is not None and prof >= config.TIER_B_PROFIT_MIN:
                if self.font_digit_data_bold:
                    dpg.bind_item_font(tp, self.font_digit_data_bold)
                dpg.bind_item_theme(tags["status_btn"], self.theme_manager.create_winner_theme(config.COLORS["pink"]))
        if is_owned:
            self._owned_row_items[idx] = tags
        else:
            self._row_items[idx] = tags

    def _update_automation_results(self) -> None:
        """Check for automation completion and highlight results."""
        st = dpg.get_value("status_text")
        if st == "STOPPED" and self._all_items and not self._highlighted:
            market_results = [i for i in self._all_items if not i.get("is_owned")]
            profits = [int(i["profit"]) for i in market_results if i.get("profit") is not None]
            if profits:
                mp = max(profits)
                if mp > 0:
                    win = next((i for i in market_results if i.get("profit") == mp), None)
                    if win:
                        self._winner_index = int(win["index"])
                        if self._winner_index in self._row_items:
                            tags = self._row_items[self._winner_index]
                            dpg.bind_item_theme(
                                tags["status_btn"],
                                self.theme_manager.create_winner_theme(config.COLORS["pink"]),
                            )
                            dpg.configure_item(tags["profit_text"], color=config.COLORS["pink"])
                            if self.font_digit_data_bold:
                                dpg.bind_item_font(tags["profit_text"], self.font_digit_data_bold)
            prices = [int(i["my_price"]) for i in market_results if i.get("my_price") is not None]
            if prices:
                min_p = min(prices)
                best_buy = next((i for i in market_results if i.get("my_price") == min_p), None)
                if best_buy:
                    self._best_buy_index = int(best_buy["index"])
                    if self._best_buy_index in self._row_items:
                        tags = self._row_items[self._best_buy_index]
                        dpg.bind_item_theme(
                            tags["status_btn"],
                            self.theme_manager.create_winner_theme(config.COLORS["cyan"]),
                        )
                        if len(tags["text_items"]) > 1:
                            dpg.configure_item(tags["text_items"][1], color=config.COLORS["cyan"])
                            if self.font_digit_data_bold:
                                dpg.bind_item_font(tags["text_items"][1], self.font_digit_data_bold)
            self._highlighted = True
        elif st == "INITIALIZING...":
            self._highlighted = False
            self._winner_index = -1
            self._best_buy_index = -1
