"""Configuration and Design System.
Centralized storage for constants, thresholds, and theme color palettes
for the Endfield Elastic Goods OCR tool.
"""

from typing import Any, Dict, Tuple

import dearpygui.dearpygui as dpg

from src.utils import resource_path


class Config:
    # --- Game Client Settings ---
    GAME_WINDOW_TITLE: str = "Endfield"
    """The title of the game window to target."""
    GAME_EXE_NAME: str = "Endfield.exe"
    """The name of the game executable."""
    # --- Strategy Thresholds ---
    # TIER S: Instant Action
    TIER_S_PRICE_MAX: int = 500
    """Always buy below this price"""
    TIER_S_PROFIT_MIN: int = 4000
    """Always sell over this profit"""
    # TIER A: Strong Recommendation
    TIER_A_PRICE_MAX: int = 800
    """Recommend buying under this price"""
    TIER_A_PROFIT_MIN: int = 3500
    """Recommend selling over this profit"""
    # TIER B: Player Discretion
    TIER_B_PRICE_MAX: int = 1000
    """Highlight below this price"""
    TIER_B_PROFIT_MIN: int = 3000
    """Highlight over this profit"""
    # --- Vision Engine Thresholds ---
    OCR_BINARIZATION_THRESHOLD: int = 127
    """Threshold for converting OCR images to black and white."""
    DIGIT_TEMPLATE_SIZE: Tuple[int, int] = (20, 30)
    """The standard size (width, height) for digit templates."""
    OCR_MATCH_THRESHOLD: float = 0.4
    """Confidence threshold for individual digit recognition."""
    COLOR_MATCH_TOLERANCE: int = 64
    """Tolerance for RGB color matching."""
    # --- Color Constants (Hex) ---
    COLOR_LOCAL_PRICE: str = "#525252"
    """Hex color code for item price tags on the grid."""
    COLOR_FRIEND_PRICE: str = "#444444"
    """Hex color code for the digits in the friend price row."""
    MARKET_TEXT_COLOR: str = "#444444"
    """Hex color code for the 'Market' section text."""
    OWNED_LOCAL_PRICE_COLOR: str = "#ffffff"
    """Hex color code for the local price in the 'Owned' section."""
    # --- Dynamic Detection Proportions ---
    COLOR_ITEM_BORDER: str = "#abcd41"
    """Hex color code for the border at the bottom of every item card."""
    ITEM_BORDER_ASPECT_RATIO: float = 28.2
    """Target aspect ratio (width/height) of the item card border island."""
    ITEM_BORDER_WIDTH_PCT: float = 0.11
    """Target width of the border island as a percentage of screen width."""
    ITEM_PRICE_ROI_HEIGHT_PCT: float = 0.044
    """Height of the price ROI above the border island as a percentage of screen height."""
    # Section Navigation and ROIs (%)
    OWNED_SECTION_ICON_POS: Tuple[float, float] = (0.027, 0.263)
    """(X, Y) coordinates for the 'Owned' section icon, normalized to screen dimensions."""
    MARKET_SECTION_ICON_POS: Tuple[float, float] = (0.027, 0.380)
    """(X, Y) coordinates for the 'Market' section icon, normalized to screen dimensions."""
    OWNED_LOCAL_PRICE_ROI: Tuple[float, float, float, float] = (0.774, 0.719, 0.818, 0.746)
    """(Left, Top, Right, Bottom) coordinates for the local price in 'Owned' section, normalized to screen dimensions."""
    # Friend View Coordinates (%)
    FRIEND_BUTTON_POS: Tuple[float, float] = (0.774, 0.638)
    """(X, Y) coordinates for the 'Friend Price' button, in percentage ratios to the screen dimensions."""
    FRIEND_PRICE_ROI: Tuple[float, float, float, float] = (0.586, 0.419, 0.670, 0.436)
    """(Left, Top, Right, Bottom) coordinates for the friend price value, in percentage ratios to the screen dimensions."""
    # --- Automation Timing (Seconds) ---
    DELAY_RETRY: float = 0.1
    """Minimal retry delay for operations."""
    DELAY_MINIMAL: float = 0.001
    """Minimal delay for rapid interactions."""
    TIMEOUT_PRICE_SCAN: float = 5.0
    """Maximum time to try scanning the price digits."""
    DELAY_OVERLAY_TRANSITION: float = 0.5
    """Delay for overlay window transition fixes."""
    DELAY_SHORT: float = 0.01
    """Short delay for rapid UI interactions."""
    # --- UI Layout & Dimensions ---
    OVERLAY_HEIGHT_PX: int = 120
    """Height of the overlay in pixels."""
    VIEWPORT_WIDTH: int = 380
    """Default width of the application viewport."""
    VIEWPORT_HEIGHT: int = 720
    """Default height of the application viewport."""
    MIN_VIEWPORT_WIDTH: int = 380
    """Minimum allowed width of the application viewport."""
    MIN_VIEWPORT_HEIGHT: int = 720
    """Minimum allowed height of the application viewport."""
    HUD_MARGIN: int = 10
    """Margin around HUD elements."""
    HUD_VIEWFINDER_SIZE: int = 40
    """Size of the HUD viewfinder square."""
    HUD_LINE_SPACING: int = 6
    """Spacing between lines in the HUD."""
    HUD_BANDS: int = 16
    """Number of horizontal bands in the HUD grid."""
    HUD_DOT_SPACING: int = 40
    """Spacing between background dots in the HUD."""
    # --- Debug Settings ---
    DEBUG_MODE: bool = False
    """Global debug flag, enabled via CLI argument."""
    # --- Asset Paths ---
    DIGIT_FONT_PATH: str = resource_path("fonts/Novecento sans Normal Regular.ttf")
    """Path to the font file used for generating digit templates."""
    ALPHABET_FONT_PATH: str = resource_path("fonts/NotoSans-Regular.ttf")
    """Path to the font file used for generating letter templates."""
    LARGE_FONT_SIZE: int = 100
    """Font size used for high-quality template generation before downsampling."""
    # --- Color Palette (RGB/RGBA) ---
    COLORS: Dict[str, Tuple[int, ...]] = {
        "transparent": (0, 0, 0, 0),
        "white": (220, 220, 220),
        "obsidian": (26, 26, 26),
        "obsidian_hover": (45, 45, 45),
        "slate": (224, 224, 224),
        "slate_hover": (210, 210, 210),
        "critical": (200, 0, 0),
        "critical_hover": (240, 60, 60),
        "critical_active": (240, 0, 0),
        "yellow": (255, 230, 0),
        "yellow_hover": (255, 240, 50),
        "yellow_active": (230, 210, 0),
        "pink": (255, 0, 253),
        "cyan": (0, 191, 255),
        "btn_hover": (150, 150, 150, 40),
        "btn_active": (150, 150, 150, 80),
        "accent_light": (160, 160, 160),
        "accent_dark": (80, 80, 80),
        "line_light": (26, 26, 26, 80),
        "line_dark": (245, 245, 245, 80),
        "text_accent_light": (80, 80, 80, 255),
        "text_accent_dark": (160, 160, 160, 255),
    }
    """Centralized color palette using RGB/RGBA tuples."""
    # --- Style Variables ---
    STYLE_VARS: Dict[Any, Any] = {
        dpg.mvStyleVar_WindowRounding: 0,
        dpg.mvStyleVar_ChildRounding: 0,
        dpg.mvStyleVar_FrameRounding: 0,
        dpg.mvStyleVar_WindowBorderSize: 0,
        dpg.mvStyleVar_ChildBorderSize: 0,
        dpg.mvStyleVar_FramePadding: (4, 4),
        dpg.mvStyleVar_ItemSpacing: (4, 4),
        dpg.mvStyleVar_CellPadding: (4, 4),
        dpg.mvStyleVar_WindowPadding: (0, 0),
    }
    """Dear PyGui style variables for consistent UI rendering."""


config = Config()
