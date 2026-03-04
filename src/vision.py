"""Vision Engine Module.
Handles computer vision tasks, template matching, and custom OCR
for digit recognition.
"""

import os
import warnings
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from src.config import config
from src.utils import logger

ImageArray = np.ndarray
warnings.filterwarnings("ignore", category=UserWarning)


class VisionEngine:
    """Core engine for image processing and object recognition.
    This class provides methods for template matching, color masking,
    and OCR functionality specifically tuned for game UI elements.
    """

    def __init__(self) -> None:
        """Initializes the VisionEngine and loads digit templates."""
        self.digit_templates: Dict[int, ImageArray] = {}
        self.char_templates: Dict[str, ImageArray] = {}
        self._generate_digit_templates()
        self._generate_char_templates()

    def _generate_digit_templates(self) -> None:
        """Generates and stores digit templates in memory using the project font.
        This replaces the need for static .png files by rendering digits 0-9
        directly to numpy arrays on initialization.
        """
        if not os.path.exists(config.DIGIT_FONT_PATH):
            logger.error(f"Digit font missing: {config.DIGIT_FONT_PATH}")
            return
        try:
            font = ImageFont.truetype(config.DIGIT_FONT_PATH, config.LARGE_FONT_SIZE)
        except Exception as e:
            logger.error(f"Digit font load failed: {e}")
            return
        for digit in "0123456789":
            try:
                dummy = Image.new("L", (1, 1), 0)
                draw = ImageDraw.Draw(dummy)
                bbox = draw.textbbox((0, 0), digit, font=font)
                w, h = int(bbox[2] - bbox[0]), int(bbox[3] - bbox[1])
                img = Image.new("L", (w + 20, h + 20), 0)
                draw = ImageDraw.Draw(img)
                draw.text((-bbox[0] + 10, -bbox[1] + 10), digit, font=font, fill=255)
                tight_bbox = img.getbbox()
                if tight_bbox:
                    img = img.crop(tight_bbox)
                img = img.resize(config.DIGIT_TEMPLATE_SIZE, Image.Resampling.LANCZOS)
                img_array = np.array(img)
                _, binarized = cv2.threshold(img_array, config.OCR_BINARIZATION_THRESHOLD, 255, cv2.THRESH_BINARY)
                self.digit_templates[int(digit)] = binarized
            except Exception as e:
                logger.error(f"Digit template failed for '{digit}': {e}")

    def _generate_char_templates(self) -> None:
        """Generates and stores character templates for 'Market' detection."""
        if not os.path.exists(config.ALPHABET_FONT_PATH):
            return
        try:
            font = ImageFont.truetype(config.ALPHABET_FONT_PATH, config.LARGE_FONT_SIZE)
        except Exception:
            return
        for char in "MarketMARKET":
            try:
                dummy = Image.new("L", (1, 1), 0)
                draw = ImageDraw.Draw(dummy)
                bbox = draw.textbbox((0, 0), char, font=font)
                w, h = int(bbox[2] - bbox[0]), int(bbox[3] - bbox[1])
                img = Image.new("L", (w + 20, h + 20), 0)
                draw = ImageDraw.Draw(img)
                draw.text((-bbox[0] + 10, -bbox[1] + 10), char, font=font, fill=255)
                tight_bbox = img.getbbox()
                if tight_bbox:
                    img = img.crop(tight_bbox)
                img = img.resize(config.DIGIT_TEMPLATE_SIZE, Image.Resampling.LANCZOS)
                img_array = np.array(img)
                _, binarized = cv2.threshold(img_array, config.OCR_BINARIZATION_THRESHOLD, 255, cv2.THRESH_BINARY)
                self.char_templates[char] = binarized
            except Exception:
                continue

    def hex_to_bgr(self, hex_color: str) -> Tuple[int, int, int]:
        """Converts a hex color string to a BGR tuple for OpenCV.
        :param hex_color: A string representing a hex color (e.g., "#FFFFFF" or "FFFFFF").
        :return: A tuple of (blue, green, red) integer values.
        :rtype: Tuple[int, int, int]
        """
        hex_color = hex_color.lstrip("#")
        rgb = tuple(int(hex_color[i : i + 2], 16) for i in (0, 2, 4))
        return (rgb[2], rgb[1], rgb[0])

    def create_color_mask(
        self,
        image: ImageArray,
        hex_target: str,
        tolerance: int = config.COLOR_MATCH_TOLERANCE,
    ) -> ImageArray:
        """Creates a binary mask isolating a specific color within a tolerance.
        :param image: The source image in BGR format.
        :param hex_target: The target hex color to isolate.
        :param tolerance: The range allowed for color matching.
        :return: A binary mask where the isolated color is white (255) and everything else is black (0).
        :rtype: ImageArray
        """
        target_bgr = np.array(self.hex_to_bgr(hex_target), dtype=int)
        lower_bound = np.clip(target_bgr - tolerance, 0, 255).astype(np.uint8)
        upper_bound = np.clip(target_bgr + tolerance, 0, 255).astype(np.uint8)
        return cv2.inRange(image, lower_bound, upper_bound)

    def recognize_digits(self, binary_mask: ImageArray) -> str:
        """Extracts a string of digits from a binarized image mask.
        Uses contour detection to isolate potential digits and matches them
        against pre-loaded templates.
        :param binary_mask: A binarized image mask containing digits.
        :return: A string containing the recognized digits.
        :rtype: str
        """
        contours, _ = cv2.findContours(binary_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        digit_rects = []
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            if w < 2 or h < 5:
                continue
            digit_rects.append((x, y, w, h))
        digit_rects = self.cluster_text_elements(digit_rects, x_max_gap_height_ratio=-1.0)
        digit_rects.sort(key=lambda r: r[0])
        recognized_chars = []
        for x, y, w, h in digit_rects:
            roi = binary_mask[y : y + h, x : x + w]
            try:
                roi_resized = cv2.resize(roi, config.DIGIT_TEMPLATE_SIZE, interpolation=cv2.INTER_AREA)
            except cv2.error:
                continue
            best_match = ("", 0.0)
            for digit, template in self.digit_templates.items():
                res = cv2.matchTemplate(roi_resized, template, cv2.TM_CCOEFF_NORMED)
                _, max_val, _, _ = cv2.minMaxLoc(res)
                if max_val > best_match[1]:
                    best_match = (str(digit), max_val)
            if best_match[1] > config.OCR_MATCH_THRESHOLD:
                recognized_chars.append(best_match[0])
            if config.DEBUG_MODE and best_match[1] > 0.3:
                logger.debug(f"Digit at ({x}, {y}) [{w}x{h}] matched '{best_match[0]}' with {best_match[1]:.3f}")
        return "".join(recognized_chars)

    def recognize_text(self, binary_mask: ImageArray) -> str:
        """Character recognition for Market boundary."""
        contours, _ = cv2.findContours(binary_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        char_rects = []
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            if w < 2 or h < 5:
                continue
            char_rects.append((x, y, w, h))
        char_rects = self.cluster_text_elements(char_rects, x_max_gap_height_ratio=-1.0)
        char_rects.sort(key=lambda r: r[0])
        recognized_chars = []
        for x, y, w, h in char_rects:
            roi = binary_mask[y : y + h, x : x + w]
            try:
                roi_resized = cv2.resize(roi, config.DIGIT_TEMPLATE_SIZE, interpolation=cv2.INTER_AREA)
            except cv2.error:
                continue
            best_match = ("", 0.0)
            for char, template in self.char_templates.items():
                res = cv2.matchTemplate(roi_resized, template, cv2.TM_CCOEFF_NORMED)
                _, max_val, _, _ = cv2.minMaxLoc(res)
                if max_val > best_match[1]:
                    best_match = (char, max_val)
            if best_match[1] > config.OCR_MATCH_THRESHOLD:
                recognized_chars.append(best_match[0])
        return "".join(recognized_chars)

    def extract_numeric_value(
        self,
        image: ImageArray,
        hex_color: str,
        tolerance: int = config.COLOR_MATCH_TOLERANCE,
        debug_name: Optional[str] = None,
    ) -> Optional[int]:
        """High-level OCR function to extract an integer from a color-coded region.
        :param image: The source image to analyze.
        :param hex_color: The hex color of the text to be recognized.
        :param tolerance: Color matching tolerance.
        :param debug_name: Optional name for saving the mask as a debug image.
        :return: The recognized integer value, or None if recognition failed.
        :rtype: Optional[int]
        """
        mask = self.create_color_mask(image, hex_target=hex_color, tolerance=tolerance)
        if debug_name:
            from src.utils import save_image

            save_image(mask, debug_name, debug_only=True)
        digits_str = self.recognize_digits(mask)
        if not digits_str:
            return None
        try:
            return int(digits_str)
        except ValueError:
            return None

    def find_text_y_coordinate(
        self,
        image: ImageArray,
        target_text: str,
        hex_color: str,
        tolerance: int = config.COLOR_MATCH_TOLERANCE,
        debug_name: Optional[str] = None,
    ) -> Optional[float]:
        mask = self.create_color_mask(image, hex_target=hex_color, tolerance=tolerance)
        if debug_name:
            from src.utils import save_image

            save_image(mask, f"{debug_name}_mask", debug_only=True)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        char_rects = []
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            if w < 2 or h < 5:
                continue
            char_rects.append((x, y, w, h))
        if not char_rects:
            return None
        clusters = self.cluster_text_elements(char_rects, x_max_gap_height_ratio=2.5)
        height = image.shape[0]
        for i, (cx, cy, cw, ch) in enumerate(clusters):
            roi = mask[cy : cy + ch, cx : cx + cw]
            recognized = self.recognize_text(roi)
            if target_text.lower() in recognized.lower() or (
                target_text.lower() == "market" and "ark" in recognized.lower()
            ):
                return (cy + ch / 2.0) / float(height)
        return None

    def find_text(
        self,
        image: ImageArray,
        target_text: str,
        hex_color: str,
        tolerance: int = config.COLOR_MATCH_TOLERANCE,
        debug_name: Optional[str] = None,
    ) -> bool:
        mask = self.create_color_mask(image, hex_target=hex_color, tolerance=tolerance)
        recognized = self.recognize_text(mask)
        return target_text.lower() in recognized.lower()

    def cluster_text_elements(
        self,
        rects: List[Tuple[int, int, int, int]],
        x_max_gap_height_ratio: float = 2.5,
        y_min_overlap_ratio: float = 0.5,
    ) -> List[Tuple[int, int, int, int]]:
        """Groups text elements using a Graph-Based Connected Components approach.
        :param rects: List of (x, y, w, h) bounding boxes.
        :param x_max_gap_height_ratio: Max horizontal gap allowed as a multiple of height.
        :param y_min_overlap_ratio: Min vertical overlap required as a ratio of the smaller height.
        :return: A list of merged (x, y, w, h) bounding boxes representing text clusters.
        :rtype: List[Tuple[int, int, int, int]]
        """
        if not rects:
            return []
        n = len(rects)
        adj = [[] for _ in range(n)]
        indexed_rects = list(enumerate(rects))
        indexed_rects.sort(key=lambda item: item[1][0])
        for i in range(n):
            idx_i, (xi, yi, wi, hi) = indexed_rects[i]
            for j in range(i + 1, n):
                idx_j, (xj, yj, wj, hj) = indexed_rects[j]
                if xj - (xi + wi) > 100:
                    break
                y_overlap_start, y_overlap_end = max(yi, yj), min(yi + hi, yj + hj)
                overlap_h = max(0, y_overlap_end - y_overlap_start)
                y_gap = max(0, yi - (yj + hj), yj - (yi + hi))
                x_overlap_start, x_overlap_end = max(xi, xj), min(xi + wi, xj + wj)
                overlap_w = max(0, x_overlap_end - x_overlap_start)
                x_gap = max(0, xi - (xj + wj), xj - (xi + wi))
                min_h, avg_h, min_w = min(hi, hj), (hi + hj) / 2.0, min(wi, wj)
                is_connected = False
                if min_h > 0 and (overlap_h / min_h) >= y_min_overlap_ratio:
                    if x_gap <= (avg_h * x_max_gap_height_ratio):
                        is_connected = True
                if not is_connected and min_w > 0 and (overlap_w / min_w) > 0.5:
                    if y_gap < (avg_h * 0.3):
                        is_connected = True
                if is_connected:
                    adj[idx_i].append(idx_j)
                    adj[idx_j].append(idx_i)
        visited, clusters = [False] * n, []
        for i in range(n):
            if not visited[i]:
                comp_indices, stack = [], [i]
                visited[i] = True
                while stack:
                    node = stack.pop()
                    comp_indices.append(node)
                    for neighbor in adj[node]:
                        if not visited[neighbor]:
                            visited[neighbor] = True
                            stack.append(neighbor)
                if comp_indices:
                    min_x = min(rects[idx][0] for idx in comp_indices)
                    min_y = min(rects[idx][1] for idx in comp_indices)
                    max_x = max(rects[idx][0] + rects[idx][2] for idx in comp_indices)
                    max_y = max(rects[idx][1] + rects[idx][3] for idx in comp_indices)
                    clusters.append((min_x, min_y, max_x - min_x, max_y - min_y))
        return clusters

    def crop_roi(self, image: ImageArray, roi_percentages: Tuple[float, float, float, float]) -> ImageArray:
        """Crops a Region of Interest (ROI) from an image based on percentage coordinates.
        :param image: The source image.
        :param roi_percentages: A tuple of (left, top, right, bottom) percentages (0.0 to 1.0).
        :return: The cropped image region.
        """
        if image is None:
            raise ValueError("Image is None")
        height, width = image.shape[:2]
        left_pct, top_pct, right_pct, bottom_pct = roi_percentages
        x1, y1 = int(left_pct * width), int(top_pct * height)
        x2, y2 = int(right_pct * width), int(bottom_pct * height)
        x1, y1, x2, y2 = max(0, x1), max(0, y1), min(width, x2), min(height, y2)
        if x1 >= x2 or y1 >= y2:
            return np.zeros((0, 0, 3), dtype=np.uint8)
        return image[y1:y2, x1:x2]
