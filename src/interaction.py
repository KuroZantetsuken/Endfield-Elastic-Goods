"""Game Interaction Layer.
Wraps the game window, handles screen capture (BitBlt), and simulates
mouse clicks and keyboard input.
"""

import os
import time
from typing import Optional, Tuple

import cv2
import numpy as np
import pydirectinput
import win32api
import win32con
import win32gui
import win32process
import win32ui

from src.config import config
from src.utils import logger


class GameClient:
    """Interface for interacting with the game window.
    :param window_title: The title of the window to target.
    :param exe_name: The filename of the executable to search for.
    :param hwnd: The window handle of the game client.
    """

    def __init__(
        self,
        window_title: str = config.GAME_WINDOW_TITLE,
        exe_name: str = config.GAME_EXE_NAME,
    ) -> None:
        """Initializes the GameClient and attempts to connect to the game window.
        :param window_title: The title of the window to target.
        :param exe_name: The filename of the executable to search for.
        """
        self.window_title: str = window_title
        self.exe_name: str = exe_name
        self.hwnd: Optional[int] = None
        self.connect()

    def connect(self) -> bool:
        """Finds the game window handle by title or executable name.
        :return: True if the window was found and connected, False otherwise.
        :rtype: bool
        """
        self.hwnd = win32gui.FindWindow(None, self.window_title)
        if self.hwnd:
            logger.info(f"Connected: '{self.window_title}'")
            return True
        logger.info(
            f"Window '{self.window_title}' missing. "
            f"Searching executable '{self.exe_name}'..."
        )
        self.hwnd = self.find_window_by_executable(self.exe_name)
        if self.hwnd:
            title = win32gui.GetWindowText(self.hwnd)
            logger.info(f"Connected: '{self.exe_name}' ('{title}')")
            return True
        logger.error("Game client not found.")
        return False

    def find_window_by_executable(self, target_exe: str) -> Optional[int]:
        """Enumerates all windows to find one belonging to the target executable.
        :param target_exe: The name of the executable to find.
        :return: The window handle (HWND) if found, otherwise None.
        :rtype: Optional[int]
        """
        found_hwnd: Optional[int] = None
        target_exe = target_exe.lower()

        def callback(hwnd: int, _: Optional[int]) -> None:
            nonlocal found_hwnd
            if found_hwnd:
                return
            if not win32gui.IsWindowVisible(hwnd):
                return
            try:
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                if pid < 1:
                    return
                h_process = win32api.OpenProcess(0x0400 | 0x0010, False, pid)
                try:
                    path = win32process.GetModuleFileNameEx(h_process, 0)
                    exe_name = os.path.basename(path).lower()
                    if exe_name == target_exe:
                        found_hwnd = hwnd
                except Exception:
                    pass
                finally:
                    win32api.CloseHandle(h_process)
            except Exception:
                pass

        try:
            win32gui.EnumWindows(callback, 0)
        except Exception as e:
            logger.error(f"Window enumeration error: {e}")
        return found_hwnd

    def activate(self) -> None:
        """Brings the game window to the foreground and ensures it has focus."""
        if self.hwnd is None:
            if not self.connect():
                return
        try:
            if self.hwnd:
                if win32gui.IsIconic(self.hwnd):
                    win32gui.ShowWindow(self.hwnd, win32con.SW_RESTORE)
                win32gui.SetForegroundWindow(self.hwnd)
                time.sleep(config.DELAY_SHORT)
                self.click(0.5, 0.15)
                time.sleep(config.DELAY_SHORT)
        except Exception as e:
            logger.error(f"Activation error: {e}")

    def get_window_rect(self) -> Optional[Tuple[int, int, int, int]]:
        """Retrieves the client area coordinates and dimensions of the window.
        :return: A tuple of (x, y, width, height) if successful, otherwise None.
        :rtype: Optional[Tuple[int, int, int, int]]
        """
        if not self.hwnd:
            return None
        try:
            rect = win32gui.GetClientRect(self.hwnd)
            point = win32gui.ClientToScreen(self.hwnd, (0, 0))
            x, y = point
            w = rect[2] - rect[0]
            h = rect[3] - rect[1]
            return (x, y, w, h)
        except Exception as e:
            logger.error(f"Window rect retrieval failed: {e}")
            return None

    def get_screenshot(self) -> Optional[np.ndarray]:
        """Captures the game window client area using BitBlt for high performance.
        :return: A BGR numpy array of the screenshot, or None if capture failed.
        :rtype: Optional[np.ndarray]
        """
        if not self.hwnd:
            return None
        rect = self.get_window_rect()
        if not rect:
            return None
        x, y, w, h = rect
        hwin = win32gui.GetDesktopWindow()
        hwindc = win32gui.GetWindowDC(hwin)
        srcdc = win32ui.CreateDCFromHandle(hwindc)
        memdc = srcdc.CreateCompatibleDC()
        bmp = win32ui.CreateBitmap()
        bmp.CreateCompatibleBitmap(srcdc, w, h)
        memdc.SelectObject(bmp)
        memdc.BitBlt((0, 0), (w, h), srcdc, (x, y), win32con.SRCCOPY)
        signed_ints_array = bmp.GetBitmapBits(True)
        img = np.frombuffer(signed_ints_array, dtype="uint8")
        img.shape = (h, w, 4)
        srcdc.DeleteDC()
        memdc.DeleteDC()
        win32gui.ReleaseDC(hwin, hwindc)
        win32gui.DeleteObject(bmp.GetHandle())
        return cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)

    def click(self, rel_x: float, rel_y: float) -> None:
        """Simulates a mouse click at relative coordinates within the game window.
        :param rel_x: Relative X coordinate (0.0 to 1.0).
        :param rel_y: Relative Y coordinate (0.0 to 1.0).
        """
        if not self.hwnd:
            return
        rect = self.get_window_rect()
        if not rect:
            return
        x, y, w, h = rect
        abs_x = int(x + rel_x * w)
        abs_y = int(y + rel_y * h)
        pydirectinput.moveTo(abs_x, abs_y)
        pydirectinput.mouseDown()
        time.sleep(config.DELAY_SHORT)
        pydirectinput.mouseUp()
        time.sleep(config.DELAY_SHORT)

    def scroll(self, amount: int = -1) -> None:
        """Simulates a mouse wheel scroll.
        :param amount: Amount to scroll. Positive is up, negative is down.
            Multiplied by 120 (one wheel notch).
        """
        win32api.mouse_event(win32con.MOUSEEVENTF_WHEEL, 0, 0, amount * 120, 0)
