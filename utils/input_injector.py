# ============================================================
# PhantomKey v6.0 - Low-Level Input Injection Module
# ============================================================
# Uses Win32 SendInput API with KEYEVENTF_UNICODE for character injection.
# This bypasses virtual key code translation and directly injects Unicode
# code points, allowing any character to be typed.
# ============================================================

import ctypes
from ctypes import wintypes
import time
import random
import sys
import os

# Add parent directory to path for config import
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import (
    INPUT_KEYBOARD,
    KEYEVENTF_KEYUP,
    KEYEVENTF_UNICODE,
    EXTRA_INFO_FLAG,
    TYPING_DELAY_MIN,
    TYPING_DELAY_MAX,
    VK_BACK,
    VK_RETURN,
    VK_TAB,
)

# ============================================================
# Win32 Structure Definitions for SendInput
# ============================================================

class KEYBDINPUT(ctypes.Structure):
    """Structure for keyboard input events."""
    _fields_ = [
        ("wVk", wintypes.WORD),           # Virtual key code (0 for Unicode)
        ("wScan", wintypes.WORD),         # Unicode character or scan code
        ("dwFlags", wintypes.DWORD),      # KEYEVENTF_* flags
        ("time", wintypes.DWORD),         # Timestamp (0 = system assigns)
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))  # Extra info
    ]


class MOUSEINPUT(ctypes.Structure):
    """Structure for mouse input events (not used but required for union)."""
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))
    ]


class HARDWAREINPUT(ctypes.Structure):
    """Structure for hardware input events (not used but required for union)."""
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD)
    ]


class INPUT_UNION(ctypes.Union):
    """Union of all input types."""
    _fields_ = [
        ("ki", KEYBDINPUT),
        ("mi", MOUSEINPUT),
        ("hi", HARDWAREINPUT)
    ]


class INPUT(ctypes.Structure):
    """Main INPUT structure for SendInput."""
    _fields_ = [
        ("type", wintypes.DWORD),
        ("union", INPUT_UNION)
    ]


# ============================================================
# Win32 API Function Bindings
# ============================================================

user32 = ctypes.windll.user32

# SendInput: Synthesizes keystrokes, mouse motions, and button clicks
SendInput = user32.SendInput
SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
SendInput.restype = wintypes.UINT


# ============================================================
# Core Injection Functions
# ============================================================

def send_unicode_char(char: str, press: bool = True, release: bool = True) -> bool:
    """
    Inject a single Unicode character using SendInput with KEYEVENTF_UNICODE.

    This bypasses virtual key code translation and directly injects the
    Unicode code point, allowing any character to be typed.

    Args:
        char: Single character to inject
        press: Send key-down event
        release: Send key-up event

    Returns:
        True if successful, False otherwise
    """
    if not char:
        return False

    code_point = ord(char)
    inputs = []

    # Create extra info pointer with our signature
    extra_info = ctypes.pointer(ctypes.c_ulong(EXTRA_INFO_FLAG))

    if press:
        # Key down event
        ki_down = KEYBDINPUT(
            wVk=0,                        # Must be 0 for Unicode
            wScan=code_point,             # Unicode code point
            dwFlags=KEYEVENTF_UNICODE,    # Unicode flag
            time=0,
            dwExtraInfo=extra_info
        )
        inp_down = INPUT(type=INPUT_KEYBOARD)
        inp_down.union.ki = ki_down
        inputs.append(inp_down)

    if release:
        # Key up event
        ki_up = KEYBDINPUT(
            wVk=0,
            wScan=code_point,
            dwFlags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP,
            time=0,
            dwExtraInfo=extra_info
        )
        inp_up = INPUT(type=INPUT_KEYBOARD)
        inp_up.union.ki = ki_up
        inputs.append(inp_up)

    if inputs:
        input_array = (INPUT * len(inputs))(*inputs)
        result = SendInput(len(inputs), input_array, ctypes.sizeof(INPUT))
        return result == len(inputs)

    return True


def send_virtual_key(vk_code: int, press: bool = True, release: bool = True) -> bool:
    """
    Send a virtual key code (for special keys like Backspace, Enter, arrows).

    Args:
        vk_code: Virtual key code (e.g., VK_BACK, VK_RETURN)
        press: Send key-down event
        release: Send key-up event

    Returns:
        True if successful
    """
    inputs = []
    extra_info = ctypes.pointer(ctypes.c_ulong(EXTRA_INFO_FLAG))

    if press:
        ki_down = KEYBDINPUT(
            wVk=vk_code,
            wScan=0,
            dwFlags=0,
            time=0,
            dwExtraInfo=extra_info
        )
        inp_down = INPUT(type=INPUT_KEYBOARD)
        inp_down.union.ki = ki_down
        inputs.append(inp_down)

    if release:
        ki_up = KEYBDINPUT(
            wVk=vk_code,
            wScan=0,
            dwFlags=KEYEVENTF_KEYUP,
            time=0,
            dwExtraInfo=extra_info
        )
        inp_up = INPUT(type=INPUT_KEYBOARD)
        inp_up.union.ki = ki_up
        inputs.append(inp_up)

    if inputs:
        input_array = (INPUT * len(inputs))(*inputs)
        result = SendInput(len(inputs), input_array, ctypes.sizeof(INPUT))
        return result == len(inputs)

    return True


def send_string(text: str, min_delay: float = TYPING_DELAY_MIN,
                max_delay: float = TYPING_DELAY_MAX) -> None:
    """
    Inject a string of characters with natural random delays.

    Handles special characters:
    - Newlines (\\n) are sent as VK_RETURN (Enter key)
    - Tabs (\\t) are sent as VK_TAB
    - Carriage returns (\\r) are skipped

    Args:
        text: String to type
        min_delay: Minimum delay between keystrokes
        max_delay: Maximum delay between keystrokes
    """
    # Initial settling delay to ensure target window is ready
    time.sleep(0.05)
    
    for char in text:
        if char == '\n':
            # Send Enter key for newlines
            send_virtual_key(VK_RETURN)
        elif char == '\t':
            # Send Tab key for tabs
            send_virtual_key(VK_TAB)
        elif char == '\r':
            # Skip carriage returns (Windows uses \r\n, we only need \n)
            continue
        else:
            send_unicode_char(char)
        time.sleep(random.uniform(min_delay, max_delay))


def send_backspace(count: int = 1) -> None:
    """
    Send multiple backspace keystrokes.

    Args:
        count: Number of backspaces to send
    """
    for _ in range(count):
        send_virtual_key(VK_BACK)
        time.sleep(random.uniform(TYPING_DELAY_MIN, TYPING_DELAY_MAX))


def send_special_key(vk_code: int) -> None:
    """
    Send a special key (Enter, Tab, Arrow keys, etc.).

    Args:
        vk_code: Virtual key code constant
    """
    send_virtual_key(vk_code)
