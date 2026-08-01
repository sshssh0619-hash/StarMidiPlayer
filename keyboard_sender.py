"""ABI-correct Windows SendInput keyboard output and window selection."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
from dataclasses import dataclass

from key_mapper import KeyStroke


user32 = ctypes.WinDLL("user32", use_last_error=True)

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008
ULONG_PTR = ctypes.c_size_t


class KEYBDINPUT(ctypes.Structure):
    """Matches the Windows KEYBDINPUT structure on both x86 and x64."""

    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class MOUSEINPUT(ctypes.Structure):
    """Included because INPUT's union size is defined by its largest member."""

    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class INPUT_UNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", INPUT_UNION)]


# The Windows API rejects cbSize when the union is incomplete: 40 bytes on
# 64-bit Windows and 28 bytes on 32-bit Windows.
_expected_input_size = 40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28
if ctypes.sizeof(INPUT) != _expected_input_size:
    raise RuntimeError(f"Unexpected Windows INPUT size: {ctypes.sizeof(INPUT)}")


LPINPUT = ctypes.POINTER(INPUT)
user32.SendInput.argtypes = (wintypes.UINT, LPINPUT, ctypes.c_int)
user32.SendInput.restype = wintypes.UINT
user32.SetForegroundWindow.argtypes = (wintypes.HWND,)
user32.SetForegroundWindow.restype = wintypes.BOOL
user32.IsWindow.argtypes = (wintypes.HWND,)
user32.IsWindow.restype = wintypes.BOOL

# Fixed IBM PC/AT Set 1 scan codes for the main section of a Korean 101/103
# keyboard.  SendInput receives these with KEYEVENTF_SCANCODE, so no Windows
# virtual-key or keyboard-layout translation occurs during playback.
SCAN_CODES = {
    "1": 0x02, "2": 0x03, "3": 0x04, "4": 0x05, "5": 0x06,
    "6": 0x07, "7": 0x08, "8": 0x09, "9": 0x0A, "0": 0x0B,
    "q": 0x10, "w": 0x11, "e": 0x12, "r": 0x13, "t": 0x14,
    "y": 0x15, "u": 0x16, "i": 0x17, "o": 0x18, "p": 0x19,
    "a": 0x1E, "s": 0x1F, "d": 0x20, "f": 0x21, "g": 0x22,
    "h": 0x23, "j": 0x24, "k": 0x25, "l": 0x26,
    "z": 0x2C, "x": 0x2D, "c": 0x2E, "v": 0x2F, "b": 0x30,
    "n": 0x31, "m": 0x32,
    "shift": 0x2A,  # left Shift
    "ctrl": 0x1D,   # left Ctrl
    "space": 0x39,
}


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

    @staticmethod
    def _input(key: str, key_up: bool) -> INPUT:
        scan_code = SCAN_CODES.get(key.lower())
        if scan_code is None:
            raise ValueError(f"Unsupported scan-code key: {key}")
        event = INPUT()
        event.type = INPUT_KEYBOARD
        event.ki.wVk = 0
        event.ki.wScan = scan_code
        event.ki.dwFlags = KEYEVENTF_SCANCODE | (KEYEVENTF_KEYUP if key_up else 0)
        event.ki.time = 0
        event.ki.dwExtraInfo = 0
        return event

    @staticmethod
    def _send(inputs: list[INPUT]) -> None:
        if not inputs:
            return
        array_type = INPUT * len(inputs)
        buffer = array_type(*inputs)
        sent = user32.SendInput(len(buffer), buffer, ctypes.sizeof(INPUT))
        if sent != len(buffer):
            error = ctypes.get_last_error()
            raise ctypes.WinError(error or 1)

    def send_stroke(self, stroke: KeyStroke) -> None:
        """Send one complete map action: modifiers down, note down/up, modifiers up."""
        inputs = [self._input(modifier, False) for modifier in stroke.modifiers]
        inputs.append(self._input(stroke.key, False))
        inputs.append(self._input(stroke.key, True))
        inputs.extend(self._input(modifier, True) for modifier in reversed(stroke.modifiers))
        self._send(inputs)
