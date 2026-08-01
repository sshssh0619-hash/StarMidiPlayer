"""Windows SendInput keyboard output and selectable target-window support."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
from dataclasses import dataclass

from key_mapper import KeyStroke

user32 = ctypes.WinDLL("user32", use_last_error=True)
INPUT_KEYBOARD, KEYEVENTF_KEYUP = 1, 0x0002


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]
class _INPUTUNION(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT)]
class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]

VK = {"shift": 0x10, "space": 0x20, "ctrl": 0x11}
VK.update({str(i): 0x30 + i for i in range(10)})
VK.update({chr(i): i for i in range(ord("a"), ord("z") + 1)})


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
    def __init__(self) -> None:
        self._target: int | None = None

    def set_target(self, hwnd: int | None) -> None:
        self._target = hwnd

    def activate_target(self) -> bool:
        return bool(self._target and user32.IsWindow(self._target) and user32.SetForegroundWindow(self._target))

    def _send(self, key: str, released: bool = False) -> None:
        vk = VK.get(key.lower())
        if vk is None:
            raise ValueError(f"Unsupported virtual key: {key}")
        event = INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(vk, 0, KEYEVENTF_KEYUP if released else 0, 0, None))
        if user32.SendInput(1, ctypes.byref(event), ctypes.sizeof(INPUT)) != 1:
            raise ctypes.WinError(ctypes.get_last_error())

    def press(self, stroke: KeyStroke) -> None:
        # Modifiers are briefly applied around key-down. This lets simultaneous MIDI notes
        # use different octaves/modes; the map triggers the note on the key-down edge.
        for modifier in stroke.modifiers: self._send(modifier)
        self._send(stroke.key)
        for modifier in reversed(stroke.modifiers): self._send(modifier, True)

    def release(self, stroke: KeyStroke) -> None:
        self._send(stroke.key, True)

    def release_all(self, strokes: list[KeyStroke]) -> None:
        for stroke in strokes:
            self.release(stroke)
