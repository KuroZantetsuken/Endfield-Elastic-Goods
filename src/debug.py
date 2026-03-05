"""Debug Module.
Contains debugging utilities, snapshot tools, and test sequences.
"""

import random
import time
from typing import Any

import dearpygui.dearpygui as dpg

from src.automation import ScanState
from src.config import config
from src.overlay import ScanOverlay
from src.utils import logger


def run_snapshot_mode(app: Any, target: str = "main") -> None:
    """Start the GUI, render frames, capture a snapshot of the target, and exit.
    :param app: The EndfieldGUI instance.
    :param target: "main" for main UI, "overlay" for scan overlay.
    """
    app._initialize_gui()
    if target == "overlay":
        logger.info("Preparing Overlay for snapshot...")
        if not app.overlay:
            app.overlay = ScanOverlay(app)
        if dpg.does_item_exist("PrimaryWindow"):
            app.overlay.show(font_header=app.font_alpha_header, font_status=app.font_alpha_data)
        app.overlay.update_status("INITIALIZING...")
        app.overlay.update_status("SCANNING GRID [1/12]")
        app.overlay.update_status("PROCESSING ITEM: LONG NAME TO TEST WIDTH")
        app.overlay.update_status("ANALYZING PIXELS...")
        app.overlay.update_status("SNAPSHOT MODE")
        start_wait = time.time()
        while time.time() - start_wait < config.DELAY_OVERLAY_TRANSITION + 0.5:
            app._handle_ui_events()
            dpg.render_dearpygui_frame()
            time.sleep(config.DELAY_SHORT)
    else:
        for i in range(15):
            app._handle_ui_events()
            dpg.render_dearpygui_frame()
            if i == 5:
                app.draw_decorations()
            time.sleep(config.DELAY_SHORT)
    app.capture_snapshot()
    dpg.destroy_context()


def run_debug_sequence(app: Any, capture: bool = True) -> None:
    """Run an automated debug sequence to verify UI states.
    Sequence: Initial -> Overlay -> Fake Results.
    :param app: The EndfieldGUI instance.
    :param capture: If True, save snapshots of each stage.
    """
    app._initialize_gui()
    logger.info("Capturing initial debug snapshot...")
    for i in range(15):
        app._handle_ui_events()
        dpg.render_dearpygui_frame()
        if i == 5:
            app.draw_decorations()
        time.sleep(config.DELAY_SHORT)
    if capture:
        app.capture_snapshot()
    logger.info("Switching to Overlay mode...")
    if not app.overlay:
        app.overlay = ScanOverlay(app)
    if dpg.does_item_exist("PrimaryWindow"):
        app.overlay.show(font_header=app.font_alpha_header, font_status=app.font_alpha_data)
    app.overlay.update_status("DEBUG SCANNING...")
    for _ in range(30):
        app._handle_ui_events()
        dpg.render_dearpygui_frame()
        time.sleep(config.DELAY_SHORT)
    if capture:
        app.capture_snapshot()
    logger.info("Returning to Main UI and populating data...")
    app.overlay.hide()
    app._reset_items_table()
    app._all_items, app._row_items, app._owned_row_items = [], {}, {}
    fake_items = []
    for i in range(1, 13):
        is_owned = i <= 4
        my_price = random.randint(300, 5400)
        friend_price = random.randint(300, 5400)
        profit = friend_price - my_price
        item = {
            "index": i,
            "my_price": my_price,
            "friend_price": friend_price,
            "profit": profit,
            "is_owned": is_owned,
        }
        fake_items.append(item)
    for item in fake_items:
        app.item_queue.put(item)
    debug_state = ScanState()
    for item in fake_items:
        debug_state.update_candidates(
            index=item["index"] - 1,
            local_price=item["my_price"],
            friend_price=item["friend_price"],
            profit=item["profit"],
            center=(0, 0),
            scene_dims=(1920, 1080),
            is_owned=item["is_owned"],
        )
    for _ in range(5):
        app._handle_ui_events()
        dpg.render_dearpygui_frame()
    dpg.set_value("status_text", "STOPPED")
    app._tiered_suggestions = debug_state.tiered_suggestions
    app._handle_ui_events()
    dpg.render_dearpygui_frame()
    time.sleep(config.DELAY_OVERLAY_TRANSITION)
    app._update_titlebar(app.current_theme == "light")
    dpg.render_dearpygui_frame()
    if capture:
        logger.info("Capturing final results snapshot...")
        app.capture_snapshot()
    dpg.destroy_context()
