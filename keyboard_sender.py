"""Game-compatible keyboard injection using the PyDirectInput backend."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
from dataclasses import dataclass

import pydirectinput

from key_mapper import KeyStroke


# PyDirectInput uses DirectInput scan-code injection internally, rather than
# normal window messages.  Disable its desktop-automation pause/fail-safe so
# real-time MIDI event timing is not altered by this wrapper.
pydirectinput.PAUSE = 0
pydirectinput.FAILSAFE = False

user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.SetForegroundWindow.argtypes = (wintypes.HWND,)
user32.SetForegroundWindow.restype = wintypes.BOOL
user32.IsWindow.argtypes = (wintypes.HWND,)
user32.IsWindow.restype = wintypes.BOOL

# PyDirectInput names for the physical left-side modifiers required by the map.
MODIFIER_NAMES = {"shift": "shiftleft", "ctrl": "ctrlleft", "space": "space"}
SUPPORTED_NOTE_KEYS = frozenset("qwertyuiopasdfghjklzxcvbnm1234567890")


@dataclass(frozen=True)
class WindowInfo:
    handle: int
    title: str


def list_windows() -> list[WindowInfo]:
    windows: list[WindowInfo] = []
    callback_type = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

    def collect(hwnd: int, _: int) -> bool:
        length = user32.GetWindowTextLengthW(hwnd)
        if user32.IsWindowVisible(hwnd) and length:
            title = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, title, len(title))
            windows.append(WindowInfo(hwnd, title.value))
        return True

    user32.EnumWindows(callback_type(collect), 0)
    return windows


class KeyboardSender:
    """Inject game input through PyDirectInput's DirectInput scan-code backend."""

    def __init__(self) -> None:
        self._target: int | None = None

    def set_target(self, hwnd: int | None) -> None:
        self._target = hwnd

    def activate_target(self) -> bool:
        return bool(self._target and user32.IsWindow(self._target) and user32.SetForegroundWindow(self._target))

    @staticmethod
    def _note_key(key: str) -> str:
        normalized = key.lower()
        if normalized not in SUPPORTED_NOTE_KEYS:
            raise ValueError(f"Unsupported game key: {key}")
        return normalized

    @staticmethod
    def _send_down(key: str) -> None:
        if not pydirectinput.keyDown(key, _pause=False):
            raise OSError(f"PyDirectInput could not press {key}")

    @staticmethod
    def _send_up(key: str) -> None:
        if not pydirectinput.keyUp(key, _pause=False):
            raise OSError(f"PyDirectInput could not release {key}")

    def send_stroke(self, stroke: KeyStroke) -> None:
        """Press modifiers, tap the game key, then release modifiers in reverse."""
        modifiers: list[str] = []
        for modifier in stroke.modifiers:
            try:
                modifiers.append(MODIFIER_NAMES[modifier])
            except KeyError as exc:
                raise ValueError(f"Unsupported modifier: {modifier}") from exc
        note_key = self._note_key(stroke.key)
        pressed_modifiers: list[str] = []
        note_is_down = False
        try:
            for modifier in modifiers:
                self._send_down(modifier)
                pressed_modifiers.append(modifier)
            self._send_down(note_key)
            note_is_down = True
        finally:
            if note_is_down:
                self._send_up(note_key)
            for modifier in reversed(pressed_modifiers):
                self._send_up(modifier)
