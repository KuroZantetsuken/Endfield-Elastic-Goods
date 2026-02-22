"""HUD Painter Module.
Handles decorative drawing for the application's industrial aesthetic.
"""

from typing import Optional, Union

import dearpygui.dearpygui as dpg

from src.config import config


class HUDPainter:
    """Handles decorative drawing for the application's industrial aesthetic.
    This class manages a double-buffering system for DPG drawing commands to
    ensure smooth updates of the background HUD elements.
    """

    def __init__(self) -> None:
        """Initialize the HUDPainter with buffer tracking."""
        self._active_buffer: int = 1
        self._back_buffer: Optional[Union[int, str]] = None
        self._front_buffer: Optional[Union[int, str]] = None

    def draw_decorations(self, current_theme: str) -> None:
        """Draws HUD decorative elements based on the current theme.
        :param current_theme: The active UI theme ('light' or 'dark').
        """
        if not dpg.does_item_exist("PrimaryWindow"):
            return
        if self._back_buffer is None:
            self._back_buffer = dpg.add_draw_node(parent="PrimaryWindow")
        if self._front_buffer is None:
            self._front_buffer = dpg.add_draw_node(parent="PrimaryWindow")
        target_node = (
            self._front_buffer if self._active_buffer == 1 else self._back_buffer
        )
        visible_node = (
            self._back_buffer if self._active_buffer == 1 else self._front_buffer
        )
        if target_node is not None:
            dpg.delete_item(target_node, children_only=True)
        w, h = dpg.get_viewport_width(), dpg.get_viewport_height()
        is_light = current_theme == "light"
        accent_color = (
            config.COLORS["accent_light"] if is_light else config.COLORS["accent_dark"]
        )
        line_spacing = config.HUD_LINE_SPACING
        h_start = int(h * 0.3)
        bands = config.HUD_BANDS
        h_range = h - h_start
        band_h = h_range / bands
        if target_node is not None:
            for i in range(0, int(w + h), line_spacing):
                for b in range(bands):
                    y1 = h - b * band_h
                    y2 = h - (b + 1) * band_h
                    if y2 < h_start:
                        y2 = h_start
                    x1, x2 = i - y1, i - y2
                    if (x1 >= 0 or x2 >= 0) and (x1 <= w or x2 <= w):
                        alpha = int(80 * (1.0 - (b / bands)))
                        if alpha > 0:
                            dpg.draw_line(
                                (x1, y1),
                                (x2, y2),
                                color=(*accent_color, alpha),
                                thickness=3,
                                parent=target_node,
                            )
                    if y2 <= h_start:
                        break
        dot_spacing = config.HUD_DOT_SPACING
        if target_node is not None:
            for x in range(0, int(w), dot_spacing):
                for y in range(0, int(h), dot_spacing):
                    dpg.draw_circle(
                        (x, y),
                        0.9,
                        color=(*accent_color, 100),
                        fill=(*accent_color, 100),
                        parent=target_node,
                    )
        margin = config.HUD_MARGIN
        size = config.HUD_VIEWFINDER_SIZE
        color_yellow = (config.COLORS["yellow"])
        color_yellow_dim = (config.COLORS["yellow"])
        line_color = (
            config.COLORS["line_light"] if is_light else config.COLORS["line_dark"]
        )
        if target_node is not None:
            dpg.draw_polygon(
                [
                    [w - 100, h + 5.0],
                    [w + 5.0, h + 5.0],
                    [w + 5.0, h - 100.0],
                    [w - 100 + 105, h - 100.0],
                ],
                color=color_yellow_dim,
                fill=color_yellow_dim,
                parent=target_node,
            )
            dpg.draw_line(
                (w - 130, h + 5),
                (w + 5, h - 130),
                color=color_yellow_dim,
                thickness=2,
                parent=target_node,
            )
            dpg.draw_polyline(
                [[margin + size, margin], [margin, margin], [margin, margin + size]],
                color=line_color,
                thickness=1,
                parent=target_node,
            )
        if dpg.does_item_exist("hero_execute_btn") and target_node is not None:
            try:
                rect_min = dpg.get_item_rect_min("hero_execute_btn")
                rect_max = dpg.get_item_rect_max("hero_execute_btn")
                if rect_min[0] < 10 or rect_min[1] < 10:
                    return
                bx, by = rect_min[0], rect_min[1]
                bw, bh = rect_max[0] - rect_min[0], rect_max[1] - rect_min[1]
                if bw < 200 or bh < 50:
                    return
                b_offset, b_len = 8, 20
                dpg.draw_polyline(
                    [
                        [bx - b_offset, by - b_offset + b_len],
                        [bx - b_offset, by - b_offset],
                        [bx - b_offset + b_len, by - b_offset],
                    ],
                    color=color_yellow,
                    thickness=2,
                    parent=target_node,
                )
                dpg.draw_polyline(
                    [
                        [bx + bw + b_offset - b_len, by - b_offset],
                        [bx + bw + b_offset, by - b_offset],
                        [bx + bw + b_offset, by - b_offset + b_len],
                    ],
                    color=color_yellow,
                    thickness=2,
                    parent=target_node,
                )
                dpg.draw_polyline(
                    [
                        [bx - b_offset, by + bh + b_offset - b_len],
                        [bx - b_offset, by + bh + b_offset],
                        [bx - b_offset + b_len, by + bh + b_offset],
                    ],
                    color=color_yellow,
                    thickness=2,
                    parent=target_node,
                )
                dpg.draw_polyline(
                    [
                        [bx + bw + b_offset - b_len, by + bh + b_offset],
                        [bx + bw + b_offset, by + bh + b_offset],
                        [bx + bw + b_offset, by + bh + b_offset - b_len],
                    ],
                    color=color_yellow,
                    thickness=2,
                    parent=target_node,
                )
            except Exception:
                pass
        if target_node is not None:
            dpg.show_item(target_node)
        if visible_node is not None:
            dpg.hide_item(visible_node)
        self._active_buffer = 0 if self._active_buffer == 1 else 1
