"""Automation Workflow Controller.
Orchestrates the high-level scanning workflow, integrating vision,
interaction, and safety components.
"""

import time
from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional, Tuple

import pydirectinput

from src.config import config
from src.interaction import GameClient
from src.utils import SafetyHandler, logger, save_image
from src.vision import VisionEngine


@dataclass
class ScanState:
    """Tracks the internal state and results of a scanning session.
    :param is_running: Whether the scanning session is active.
    :param max_profit: The highest profit found so far.
    :param min_local_price: The lowest local price found so far.
    :param best_sell_item: Data for the best selling opportunity (highest profit).
    :param best_buy_item: Data for the best buying opportunity (lowest local price).
    """

    is_running: bool = False
    max_profit: float = -float("inf")
    min_local_price: float = float("inf")
    best_sell_item: Optional[Dict[str, Any]] = None
    best_buy_item: Optional[Dict[str, Any]] = None

    def update_candidates(
        self,
        index: int,
        local_price: int,
        friend_price: int,
        profit: int,
        center: Tuple[int, int],
        scene_dims: Tuple[int, int],
    ) -> None:
        """Updates best buy/sell candidates based on strategy thresholds.
        :param index: The index of the item in the grid.
        :param local_price: Local price for the item.
        :param friend_price: Friend's price of the item.
        :param profit: Calculated profit (friend - local).
        :param center: Center coordinates of the item (x, y).
        :param scene_dims: Dimensions of the scene (height, width).
        """
        if profit > self.max_profit:
            self.max_profit = float(profit)
            self.best_sell_item = {
                "index": index,
                "local_price": local_price,
                "friend_price": friend_price,
                "profit": profit,
                "center": center,
                "scene_dims": scene_dims,
                "type": "SELL",
            }
        if local_price < self.min_local_price:
            self.min_local_price = float(local_price)
            self.best_buy_item = {
                "index": index,
                "local_price": local_price,
                "friend_price": friend_price,
                "profit": profit,
                "center": center,
                "scene_dims": scene_dims,
                "type": "BUY",
            }

    @property
    def tiered_suggestions(self) -> Dict[str, Optional[Dict[str, Any]]]:
        """Determines suggested actions for each charge tier (320, 640, 960).
        Tiers:
          Tier S (320/960): Instant Action (Must Buy/Sell).
          Tier A (640/960): Strong Recommendation (Likely Buy/Sell).
          Tier B (960/960): Player Discretion (Safe Buy/Sell).
        """
        best_sell = self.best_sell_item
        best_buy = self.best_buy_item
        suggestions: Dict[str, Optional[Dict[str, Any]]] = {
            "320": None,
            "640": None,
            "960": None,
        }

        def get_action_for_tier(tier_prefix: str, price_max: int, profit_min: int) -> Optional[Dict[str, Any]]:
            if best_sell and best_sell["profit"] >= profit_min:
                action = best_sell.copy()
                action["action_type"] = "SELL"
                action["tier"] = tier_prefix
                return action
            if best_buy and best_buy["local_price"] <= price_max:
                action = best_buy.copy()
                action["action_type"] = "STOCK"
                action["tier"] = tier_prefix
                return action
            return None

        suggestions["320"] = get_action_for_tier("S", config.TIER_S_PRICE_MAX, config.TIER_S_PROFIT_MIN)
        suggestions["640"] = get_action_for_tier("A", config.TIER_A_PRICE_MAX, config.TIER_A_PROFIT_MIN)
        suggestions["960"] = get_action_for_tier("B", config.TIER_B_PRICE_MAX, config.TIER_B_PROFIT_MIN)
        return suggestions

    @property
    def suggested_action(self) -> Optional[Dict[str, Any]]:
        """Legacy property for backward compatibility, returns best available action."""
        tiers = self.tiered_suggestions
        return tiers["320"] or tiers["640"] or tiers["960"]


class AutomationController:
    """Main automation driver for the Endfield Elastic Goods scanner.
    :param client: Interface for game window interaction.
    :param vision: Core engine for vision and OCR tasks.
    :param safety: Manages safe input blocking and termination.
    :param state: Current session state and results.
    """

    def __init__(
        self,
        status_callback: Optional[Callable[[str], None]] = None,
        item_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
        finished_callback: Optional[Callable[[], None]] = None,
    ) -> None:
        """Initializes the AutomationController.
        :param status_callback: Callback for status message updates.
        :param item_callback: Callback for individual item scan results.
        :param finished_callback: Callback for when the workflow completes.
        """
        self.client: GameClient = GameClient()
        self.vision: VisionEngine = VisionEngine()
        self.safety: SafetyHandler = SafetyHandler(log_callback=status_callback)
        self.state: ScanState = ScanState()
        self.status_callback: Optional[Callable[[str], None]] = status_callback
        self.item_callback: Optional[Callable[[Dict[str, Any]], None]] = item_callback
        self.finished_callback: Optional[Callable[[], None]] = finished_callback

    def _log(self, message: str, level: str = "info") -> None:
        """Logs a message and triggers the status callback if set.
        :param message: The message to log.
        :param level: Logging level ('info' or 'error').
        """
        if level == "error":
            logger.error(message)
        else:
            logger.info(message)
        if self.status_callback:
            self.status_callback(message)

    def _check_abort(self) -> bool:
        """Checks if the automation should be terminated.
        :return: True if termination is requested, False otherwise.
        :rtype: bool
        """
        return self.safety.check_termination(self.stop)

    def stop(self) -> None:
        """Signals the automation to stop."""
        self.state.is_running = False
        self._log("Stopping automation.")

    def start(self) -> None:
        """Starts the automation workflow."""
        self.state = ScanState(is_running=True)
        self.safety.set_block_input(True, client=self.client)
        self._log("Automation engaged.")
        try:
            self._execute_workflow()
        except Exception as e:
            self._log(f"Runtime failure: {e}", level="error")
        finally:
            self.safety.set_block_input(False)
            self.state.is_running = False
            if self.finished_callback:
                self.finished_callback()

    def _execute_workflow(self) -> None:
        """Orchestrates the sequence of automation steps."""
        self._log("Workflow initialized.")
        self.client.activate()
        if self._check_abort():
            return
        self._log("Navigating to grid bottom...")
        self._scroll_to_grid_end()
        if self._check_abort():
            return
        self._scan_and_process_grid()
        self._log("Workflow complete.")
        best_sell = self.state.best_sell_item
        best_buy = self.state.best_buy_item
        if best_sell:
            self._log(f"Best Sell: #{best_sell['index'] + 1} (Profit: {best_sell['profit']})")
        if best_buy:
            self._log(f"Best Buy: #{best_buy['index'] + 1} (Price: {best_buy['local_price']})")
        suggestion = self.state.suggested_action
        if suggestion:
            action_type = suggestion.get("type", "TRADE")
            val = suggestion["profit"] if action_type == "SELL" else suggestion["local_price"]
            self._log(f"SUGGESTION: {action_type} Item #{suggestion['index'] + 1} ({val})")
            self._click_best_item()
        else:
            self._log("No definitive action suggested.")

    def _scroll_to_grid_end(self) -> None:
        """Scrolls the grid to the bottom to ensure all items are loaded."""
        rect = self.client.get_window_rect()
        if rect:
            x, y, w, h = rect
            pydirectinput.moveTo(x + w // 2, y + h // 2)
            time.sleep(config.DELAY_MINIMAL)
        self.client.scroll(-2)
        time.sleep(config.DELAY_SCROLL_SETTLE)

    def _click_normalized(self, x_pct: float, y_pct: float) -> None:
        """Clicks a point on the client window using normalized coordinates.
        :param x_pct: Horizontal percentage (0.0 to 1.0).
        :param y_pct: Vertical percentage (0.0 to 1.0).
        """
        self.client.click(x_pct, y_pct)

    def _scan_and_process_grid(self) -> None:
        """Dynamically detects item cards based on their yellow bottom borders."""
        self._log("Starting dynamic grid scan...")
        import cv2

        screenshot = self.client.get_screenshot()
        if screenshot is None:
            self._log("Failed to get screenshot for dynamic scan.", level="error")
            return
        scene_h, scene_w = screenshot.shape[:2]
        save_image(screenshot, "grid", debug_only=True)
        mask = self.vision.create_color_mask(screenshot, config.COLOR_ITEM_BORDER)
        save_image(mask, "grid_mask", debug_only=True)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        raw_items = []
        target_aspect = config.ITEM_BORDER_ASPECT_RATIO
        target_w_pct = config.ITEM_BORDER_WIDTH_PCT
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            if w == 0 or h == 0:
                continue
            aspect_ratio = w / float(h)
            w_pct = w / float(scene_w)
            if w_pct > 0.05 and config.DEBUG_MODE:
                self._log(f"Contour at {x},{y} - w:{w}({w_pct:.4f}) h:{h} aspect:{aspect_ratio:.2f}")
            if (
                abs(aspect_ratio - target_aspect) / target_aspect < 0.15
                and abs(w_pct - target_w_pct) / target_w_pct < 0.10
            ):
                roi_left_pct = x / float(scene_w)
                roi_right_pct = (x + w) / float(scene_w)
                roi_bottom_pct = y / float(scene_h)
                roi_top_pct = max(0.0, roi_bottom_pct - config.ITEM_PRICE_ROI_HEIGHT_PCT)
                item_roi = (roi_left_pct, roi_top_pct, roi_right_pct, roi_bottom_pct)
                center_x_pct = (x + w / 2.0) / float(scene_w)
                center_y_pct = (y + h / 2.0) / float(scene_h)
                raw_items.append(
                    {
                        "roi": item_roi,
                        "center": (center_x_pct, center_y_pct),
                        "y_coord": center_y_pct,
                        "x_coord": center_x_pct,
                    }
                )
        debug_img = screenshot.copy()
        for item in raw_items:
            x1 = int(item["roi"][0] * scene_w)
            y1 = int(item["roi"][1] * scene_h)
            x2 = int(item["roi"][2] * scene_w)
            y2 = int(item["roi"][3] * scene_h)
            cv2.rectangle(debug_img, (x1, y1), (x2, y2), (0, 255, 0), 2)
        save_image(debug_img, "grid_regions", debug_only=True)
        raw_items.sort(key=lambda item: (round(item["y_coord"], 1), item["x_coord"]))
        item_coordinates = []
        for i, item in enumerate(raw_items):
            item["index"] = i
            item_coordinates.append(item)
        total_slots = len(item_coordinates)
        self._log(f"Generated coordinates for {total_slots} potential slots.")
        if total_slots == 0:
            self._log("No valid items detected on screen.", level="error")
            return
        for i, item_data in enumerate(item_coordinates):
            if self._check_abort() or not self.state.is_running:
                break
            self._log(f"Checking slot {i + 1}/{total_slots}...")
            screenshot = self.client.get_screenshot()
            if screenshot is None:
                self._log("Screenshot failed, skipping slot.")
                continue
            roi_crop = self.vision.crop_roi(screenshot, item_data["roi"])
            save_image(roi_crop, f"slot_{i + 1:02d}_local", debug_only=True)
            local_price = self.vision.extract_numeric_value(
                roi_crop, config.COLOR_LOCAL_PRICE, debug_name=f"slot_{i + 1:02d}_local_mask"
            )
            if local_price is None:
                self._log(f"Slot {i + 1} appears empty. Skipping.")
                continue
            self._log(f"Local Price: {local_price}")
            cx, cy = item_data["center"]
            self._click_normalized(cx, cy)
            fx, fy = config.FRIEND_BUTTON_POS
            self._click_normalized(fx, fy)
            friend_price = self._scan_friend_price(item_index=i + 1)
            if friend_price is None:
                self._log(
                    f"Could not read friend price for item {i + 1}. Skipping.",
                    level="error",
                )
                pydirectinput.press("esc")
                time.sleep(config.DELAY_MINIMAL)
                pydirectinput.press("esc")
                time.sleep(config.DELAY_MINIMAL)
                continue
            self._log(f"Friend Price: {friend_price}")
            scene_dims = screenshot.shape[:2]
            center_px = (int(cx * scene_dims[1]), int(cy * scene_dims[0]))
            self._evaluate_item(item_data["index"], local_price, friend_price, center_px, scene_dims)
            pydirectinput.press("esc")
            time.sleep(config.DELAY_MINIMAL)
            pydirectinput.press("esc")
            time.sleep(config.DELAY_MINIMAL)

    def _scan_friend_price(self, item_index: int = 0) -> Optional[int]:
        """Scans for the friend price with retries.
        :param item_index: Index of the current item for debug logging.
        """
        start_time = time.time()
        attempt = 1
        while time.time() - start_time < config.TIMEOUT_PRICE_SCAN:
            if self._check_abort():
                return None
            screenshot = self.client.get_screenshot()
            if screenshot is None:
                continue
            crop = self.vision.crop_roi(screenshot, config.FRIEND_PRICE_ROI)
            save_image(
                crop,
                f"slot_{item_index:02d}_friend_attempt_{attempt}",
                debug_only=True,
            )
            price = self.vision.extract_numeric_value(
                crop, config.COLOR_FRIEND_PRICE, debug_name=f"slot_{item_index:02d}_friend_attempt_{attempt}_mask"
            )
            if price is not None:
                return price
            attempt += 1
            time.sleep(config.DELAY_RETRY)
        return None

    def _evaluate_item(
        self,
        index: int,
        local_price: Optional[int],
        friend_price: Optional[int],
        center: Tuple[int, int],
        scene_dims: Tuple[int, int],
    ) -> None:
        """Calculates profit and updates the best item and external callbacks.
        :param index: Item index.
        :param local_price: Extracted local price.
        :param friend_price: Extracted friend's price.
        :param center: Item center coordinates.
        :param scene_dims: Scene dimensions.
        """
        profit = None
        if local_price is not None and friend_price is not None:
            profit = friend_price - local_price
            self.state.update_candidates(index, local_price, friend_price, profit, center, scene_dims)
        else:
            self._log(f"Result #{index + 1} incomplete.")
        if self.item_callback:
            self.item_callback(
                {
                    "index": index + 1,
                    "my_price": local_price,
                    "friend_price": friend_price,
                    "profit": profit,
                }
            )

    def _click_best_item(self) -> None:
        """Navigates to the best item found during the scan."""
        suggestion = self.state.suggested_action
        if not suggestion:
            return
        center_px = suggestion["center"]
        scene_dims = suggestion["scene_dims"]
        nx = center_px[0] / scene_dims[1]
        ny = center_px[1] / scene_dims[0]
        self._log(f"Selecting target #{suggestion['index'] + 1}...")
        self._click_normalized(nx, ny)
        time.sleep(config.DELAY_MINIMAL)
