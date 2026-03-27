"""System Utilities.
Low-level OS interactions: logging, path resolution, Win32 API helpers,
and input safety (blocking/clipping).
"""

import ctypes
import ctypes.wintypes
import logging
import os
import sys
import time
import winreg
from typing import Any, Callable, Optional


def setup_logger(name: str = "EndfieldBot") -> logging.Logger:
    """Initializes and configures the application logger.
    :param name: The name of the logger instance. Defaults to "EndfieldBot".
    :return: The configured logging.Logger instance.
    :rtype: logging.Logger
    """
    logger_instance: logging.Logger = logging.getLogger(name)
    logger_instance.setLevel(logging.INFO)
    console_handler: logging.StreamHandler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_formatter: logging.Formatter = logging.Formatter("%(message)s", datefmt="%H:%M:%S")
    console_handler.setFormatter(console_formatter)

    if not logger_instance.handlers:
        logger_instance.addHandler(console_handler)
    return logger_instance


def enable_file_logging(logger_instance: logging.Logger) -> None:
    """Enables file logging for debug mode."""
    log_dir: str = "logs"
    if not os.path.exists(log_dir):
        os.makedirs(log_dir)
    log_file: str = os.path.join(log_dir, "debug.log")
    try:
        with open(log_file, "w", encoding="utf-8") as f:
            f.write("")
    except Exception:
        pass
    file_handler: logging.FileHandler = logging.FileHandler(log_file)
    file_handler.setLevel(logging.DEBUG)
    file_formatter: logging.Formatter = logging.Formatter(
        "[%(asctime)s] %(levelname)-8s // %(message)s", datefmt="%H:%M:%S"
    )
    file_handler.setFormatter(file_formatter)
    logger_instance.addHandler(file_handler)


def save_image(image: Any, filename: str, folder: str = "logs", debug_only: bool = False) -> Optional[str]:
    """Saves an image to the specified directory.
    :param image: The numpy array image to save.
    :param filename: The filename (including extension unless debug_only=True).
    :param folder: The directory to save into. Defaults to "logs".
    :param debug_only: If True, only saves if DEBUG_MODE is active, and appends timestamp.
    :return: The full path to the saved file, or None if failed or skipped.
    """
    from datetime import datetime

    import cv2

    from src.config import config

    if not config.DEBUG_MODE and (debug_only or folder == "logs"):
        return None
    if debug_only:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        final_filename = f"{filename}_{timestamp}.png"
    else:
        final_filename = filename
    if not os.path.exists(folder):
        os.makedirs(folder)
    filepath = os.path.join(folder, final_filename)
    try:
        cv2.imwrite(filepath, image)
        if debug_only:
            logger.debug(f"Saved debug snapshot: {filepath}")
        return filepath
    except Exception as e:
        logger.error(f"Failed to save image {final_filename}: {e}")
        return None


def resource_path(relative_path: str) -> str:
    """Resolves the absolute path to a resource file for dev and PyInstaller.
    :param relative_path: The relative path to the resource from the project root.
    :return: The absolute path to the resource file.
    :rtype: str
    """
    base_path = getattr(sys, "_MEIPASS", os.path.abspath("."))
    return os.path.join(base_path, relative_path)


def is_admin() -> bool:
    """Checks if the current process is running with Administrator privileges.
    :return: True if running as administrator, False otherwise.
    :rtype: bool
    """
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except Exception:
        return False


def get_system_theme() -> str:
    """Detects the current Windows system theme (Light/Dark mode).
    :return: "light" if the system is in light mode, "dark" otherwise.
    :rtype: str
    """
    try:
        registry = winreg.ConnectRegistry(None, winreg.HKEY_CURRENT_USER)
        key = winreg.OpenKey(registry, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")
        value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
        winreg.CloseKey(key)
        return "light" if value == 1 else "dark"
    except Exception:
        return "dark"


logger: logging.Logger = setup_logger()
"""Global application logger instance."""


class SafetyHandler:
    """Manages input safety and termination signals.
    This class provides mechanisms to block user input and check for
    emergency termination signals (e.g., the ESC key).
    """

    def __init__(self, log_callback: Optional[Callable[[str], None]] = None) -> None:
        """Initializes the SafetyHandler.
        :param log_callback: Optional function to receive log messages.
        """
        self.log_callback: Optional[Callable[[str], None]] = log_callback
        self._block_input_active: bool = False

    def _log_status(self, message: str, level: str = "info") -> None:
        """Internal helper to log status messages via logger and callback.
        :param message: The message to log.
        :param level: The log level ("info" or "error").
        """
        if level == "error":
            logger.error(message)
        else:
            logger.info(message)
        if self.log_callback is not None:
            self.log_callback(message)

    def set_block_input(self, block: bool, client: Optional[Any] = None) -> None:
        """Turn input blocking on or off.
        :param block: Whether to block user input.
        :param client: Optional game client object to determine window bounds for cursor clipping.
        """
        if block != self._block_input_active:
            self._block_input_active = block
            try:
                if block and client:
                    rect = client.get_window_rect()
                    if rect:
                        import win32api

                        x, y, w, h = rect
                        curr_x, curr_y = win32api.GetCursorPos()
                        curr_x = max(x, min(x + w - 1, curr_x))
                        curr_y = max(y, min(y + h - 1, curr_y))
                        ctypes.windll.user32.ClipCursor(
                            ctypes.byref(ctypes.wintypes.RECT(curr_x, curr_y, curr_x + 1, curr_y + 1))
                        )
                        self._log_status("Input lock engaged.")
                else:
                    ctypes.windll.user32.ClipCursor(None)
                    if not block:
                        self._log_status("Input lock disengaged.")
                ctypes.windll.user32.BlockInput(block)
                self._log_status(f"Input {'blocked' if block else 'restored'}.")
            except Exception as e:
                self._log_status(f"Input lock failure: {e}", level="error")

    def check_termination(self, stop_callback: Callable[[], None]) -> bool:
        """Check if ESC was pressed to stop everything.
        :param stop_callback: Function to call if termination is requested.
        :return: True if termination was triggered, False otherwise.
        :rtype: bool
        """
        was_blocked: bool = self._block_input_active
        if was_blocked:
            ctypes.windll.user32.BlockInput(False)
            time.sleep(0.025)
        is_esc_pressed: bool = any(ctypes.windll.user32.GetAsyncKeyState(0x1B) & 0x8000 for _ in range(3))
        if is_esc_pressed:
            self._log_status("Termination signal received.")
            self._block_input_active = False
            try:
                ctypes.windll.user32.ClipCursor(None)
            except Exception:
                pass
            stop_callback()
            return True
        if was_blocked:
            ctypes.windll.user32.BlockInput(True)
        return False
