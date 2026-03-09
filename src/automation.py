"""Automation Workflow Controller.
Orchestrates the high-level scanning workflow, integrating vision,
interaction, and safety components.
"""

import time
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np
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
    :param owned_items: List of scanned items in the owned section.
    :param market_items: List of scanned items in the market section.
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
        is_owned: bool = False,
    ) -> None:
        """Updates best buy/sell candidates based on strategy thresholds.
        :param index: The index of the item in the grid.
        :param local_price: Local price for the item.
        :param friend_price: Friend's price of the item.
        :param profit: Calculated profit (friend - local).
        :param center: Center coordinates of the item (x, y).
        :param scene_dims: Dimensions of the scene (height, width).
        :param is_owned: Whether the item is from the owned section.
        """
        item_data = {
            "index": index,
            "local_price": local_price,
            "friend_price": friend_price,
            "profit": profit,
            "center": center,
            "scene_dims": scene_dims,
            "type": "SELL" if profit > 0 else "BUY",
            "is_owned": is_owned,
        }
        if not is_owned:
            if profit > self.max_profit:
                self.max_profit = float(profit)
                self.best_sell_item = item_data
            if local_price < self.min_local_price:
                self.min_local_price = float(local_price)
                self.best_buy_item = item_data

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
        self._log("Scanning 'Owned' section...")
        self._click_normalized(*config.OWNED_SECTION_ICON_POS)
        if self._check_abort():
            return
        self._scan_section(is_owned=True)
        if self._check_abort():
            return
        self._log("Scanning 'Market' section...")
        self._click_normalized(*config.MARKET_SECTION_ICON_POS)
        if self._check_abort():
            return
        self._scan_section(is_owned=False)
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

    def _scan_section(self, is_owned: bool) -> None:
        """Scans the current section for items based on the 'Market' boundary.
        :param is_owned: True if scanning the 'Owned' section, False for 'Market'.
        """
        screenshot = self.client.get_screenshot()
        if screenshot is None:
            self._log("Failed to get screenshot for section scan.", level="error")
            return
        market_y = self.vision.find_text_y_coordinate(
            screenshot,
            "Market",
            config.MARKET_TEXT_COLOR,
            debug_name=f"section_scan_{'owned' if is_owned else 'market'}",
        )
        if market_y is None:
            self._log("Could not find 'Market' text boundary.", level="error")
            return
        self._log(f"'Market' boundary found at Y={market_y:.3f}")
        if config.DEBUG_MODE:
            import cv2

            debug_img = screenshot.copy()
            h, w = debug_img.shape[:2]
            y_px = int(market_y * h)
            cv2.line(debug_img, (0, y_px), (w, y_px), (0, 0, 255), 2)
            save_image(debug_img, "market_boundary", debug_only=True)
        items = self._detect_items(screenshot)
        if not items:
            self._log("No items detected in this section.")
            return
        if is_owned:
            filtered_items = [item for item in items if item["y_coord"] < market_y]
        else:
            filtered_items = [item for item in items if item["y_coord"] > market_y]
        self._log(f"Processing {len(filtered_items)} items in section.")
        for i, item_data in enumerate(filtered_items):
            if self._check_abort() or not self.state.is_running:
                break
            self._process_item(item_data, is_owned)

    def _detect_items(self, screenshot: np.ndarray) -> List[Dict[str, Any]]:
        """Detects item cards in the given screenshot.
        :param screenshot: The image to scan for items.
        :return: A list of item data dictionaries.
        """
        import cv2

        scene_h, scene_w = screenshot.shape[:2]
        mask = self.vision.create_color_mask(screenshot, config.COLOR_ITEM_BORDER)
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
        raw_items.sort(key=lambda item: (round(item["y_coord"], 1), item["x_coord"]))
        for i, item in enumerate(raw_items):
            item["index"] = i
        return raw_items

    def _process_item(self, item_data: Dict[str, Any], is_owned: bool) -> None:
        """Processes a single item: clicks, scans prices, and evaluates.
        :param item_data: Data about the item to process.
        :param is_owned: Whether the item is in the 'Owned' section.
        """
        self._log(f"Processing item #{item_data['index'] + 1}...")
        grid_price = None
        screenshot = self.client.get_screenshot()
        if screenshot is not None:
            roi_crop = self.vision.crop_roi(screenshot, item_data["roi"])
            grid_price = self.vision.extract_numeric_value(
                roi_crop, config.COLOR_LOCAL_PRICE, debug_name=f"item_{item_data['index']}_grid_price"
            )
        if grid_price is None:
            self._log(
                f"Failed to read grid price for {'Owned' if is_owned else 'Market'} item #{item_data['index'] + 1}. Skipping."
            )
            return
        self._log(f"Item #{item_data['index'] + 1} - Grid Price: {grid_price}")
        cx, cy = item_data["center"]
        self._click_normalized(cx, cy)
        time.sleep(config.DELAY_MINIMAL)
        updated_local_price = None
        if is_owned:
            time.sleep(0.2)
            screenshot = self.client.get_screenshot()
            if screenshot is not None:
                roi_crop = self.vision.crop_roi(screenshot, config.OWNED_LOCAL_PRICE_ROI)
                updated_local_price = self.vision.extract_numeric_value(
                    roi_crop, config.OWNED_LOCAL_PRICE_COLOR, debug_name=f"item_{item_data['index']}_owned_local_price"
                )
            if updated_local_price is None:
                self._log("Failed to read updated local price for Owned item. Skipping.")
                pydirectinput.press("esc")
                return
            else:
                self._log(f"Item #{item_data['index'] + 1} - Updated Local Price: {updated_local_price}")
        fx, fy = config.FRIEND_BUTTON_POS
        self._click_normalized(fx, fy)
        time.sleep(config.DELAY_MINIMAL)
        friend_price = self._scan_friend_price(item_index=item_data["index"] + 1)
        if friend_price is None:
            self._log(f"Could not read friend price for item #{item_data['index'] + 1}. Skipping.", level="error")
            pydirectinput.press("esc")
            time.sleep(config.DELAY_MINIMAL)
            pydirectinput.press("esc")
            return
        local_price_to_store = None
        if is_owned:
            if updated_local_price is None or friend_price is None or grid_price is None:
                self._log("Missing price data for Owned item evaluation.")
                return
            sell_price = max(updated_local_price, friend_price)
            profit = sell_price - grid_price
            local_price_to_store = updated_local_price
            self._log(
                f"Item #{item_data['index'] + 1} - Buy: {grid_price} | Updated Local: {updated_local_price} | Friend: {friend_price} | Profit: {profit}"
            )
        else:
            if friend_price is None or grid_price is None:
                self._log("Missing price data for Market item evaluation.")
                return
            profit = friend_price - grid_price
            local_price_to_store = grid_price
            self._log(
                f"Item #{item_data['index'] + 1} - Local: {grid_price} | Friend: {friend_price} | Profit: {profit}"
            )
        if local_price_to_store is None:
            self._log("Failed to determine local price to store.")
            return
        current_screenshot = self.client.get_screenshot()
        if current_screenshot is None:
            self._log("Failed to get screenshot for final evaluation.")
            return
        scene_dims = current_screenshot.shape[:2]
        center_px = (int(cx * scene_dims[1]), int(cy * scene_dims[0]))
        self.state.update_candidates(
            item_data["index"], local_price_to_store, friend_price, profit, center_px, scene_dims, is_owned=is_owned
        )
        if self.item_callback:
            self.item_callback(
                {
                    "index": item_data["index"] + 1,
                    "my_price": local_price_to_store,
                    "friend_price": friend_price,
                    "profit": profit,
                    "is_owned": is_owned,
                }
            )
        pydirectinput.press("esc")
        time.sleep(config.DELAY_MINIMAL)
        pydirectinput.press("esc")
        time.sleep(config.DELAY_MINIMAL)

    def _click_best_item(self) -> None:
        """Navigates to the best item found during the scan."""
        suggestion = self.state.suggested_action
        if not suggestion:
            return
        if suggestion.get("is_owned"):
            self._click_normalized(*config.OWNED_SECTION_ICON_POS)
        else:
            self._click_normalized(*config.MARKET_SECTION_ICON_POS)
        center_px = suggestion["center"]
        scene_dims = suggestion["scene_dims"]
        nx = center_px[0] / scene_dims[1]
        ny = center_px[1] / scene_dims[0]
        self._log(f"Selecting target #{suggestion['index'] + 1}...")
        self._click_normalized(nx, ny)
        time.sleep(config.DELAY_MINIMAL)

    def _click_normalized(self, x_pct: float, y_pct: float) -> None:
        """Clicks a point on the client window using normalized coordinates.
        :param x_pct: Horizontal percentage (0.0 to 1.0).
        :param y_pct: Vertical percentage (0.0 to 1.0).
        """
        self.client.click(x_pct, y_pct)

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
                time.sleep(config.DELAY_RETRY)
                second_screenshot = self.client.get_screenshot()
                if second_screenshot is not None:
                    second_crop = self.vision.crop_roi(second_screenshot, config.FRIEND_PRICE_ROI)
                    second_price = self.vision.extract_numeric_value(
                        second_crop,
                        config.COLOR_FRIEND_PRICE,
                        debug_name=f"slot_{item_index:02d}_friend_attempt_{attempt}_second_mask",
                    )
                    if second_price == price:
                        return price
            attempt += 1
            time.sleep(config.DELAY_RETRY)
        return None
