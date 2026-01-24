"""
PhantomKey Input Injector
=========================
Low-level keyboard input injection using Windows SendInput API.
Uses hardware scancodes for maximum compatibility and stealth.

Key Features:
- Scancode-based input (bypasses most software keyboard hooks)
- dwExtraInfo signature for self-identification
- Human-like random typing delays
- Support for special keys (Enter, Tab, Arrows, etc.)
"""

import ctypes
from ctypes import wintypes
import time
import random
import sys

# Import configuration
sys.path.insert(0, '..')
from config import (
    TYPING_DELAY_MIN, TYPING_DELAY_MAX,
    PAUSE_DELAY_MIN, PAUSE_DELAY_MAX,
    EXTRA_INFO_FLAG,
    INPUT_KEYBOARD, INPUT_MOUSE,
    KEYEVENTF_KEYUP, KEYEVENTF_SCANCODE, KEYEVENTF_EXTENDEDKEY, KEYEVENTF_UNICODE,
    MAPVK_VK_TO_VSC,
    VK_BACK, VK_TAB, VK_RETURN, VK_SHIFT, VK_CONTROL, VK_MENU,
    VK_SPACE, VK_LEFT, VK_UP, VK_RIGHT, VK_DOWN, VK_DELETE, VK_ESCAPE,
    SCANCODE_MAP, EXTENDED_KEYS
)

# =============================================================================
# WINDOWS API STRUCTURES
# =============================================================================

class KEYBDINPUT(ctypes.Structure):
    """
    Windows KEYBDINPUT structure for keyboard input.
    https://docs.microsoft.com/en-us/windows/win32/api/winuser/ns-winuser-keybdinput
    """
    _fields_ = [
        ("wVk", wintypes.WORD),           # Virtual-key code (0 if using scancode)
        ("wScan", wintypes.WORD),         # Hardware scan code
        ("dwFlags", wintypes.DWORD),      # Flags (keyup, scancode, etc.)
        ("time", wintypes.DWORD),         # Timestamp (0 = system will provide)
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))  # Extra info pointer
    ]


class MOUSEINPUT(ctypes.Structure):
    """
    Windows MOUSEINPUT structure for mouse input.
    https://docs.microsoft.com/en-us/windows/win32/api/winuser/ns-winuser-mouseinput
    """
    _fields_ = [
        ("dx", wintypes.LONG),            # X coordinate or delta
        ("dy", wintypes.LONG),            # Y coordinate or delta
        ("mouseData", wintypes.DWORD),    # Wheel delta or button data
        ("dwFlags", wintypes.DWORD),      # Mouse event flags
        ("time", wintypes.DWORD),         # Timestamp
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))
    ]


class HARDWAREINPUT(ctypes.Structure):
    """
    Windows HARDWAREINPUT structure for hardware input.
    """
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
    """
    Windows INPUT structure for SendInput.
    https://docs.microsoft.com/en-us/windows/win32/api/winuser/ns-winuser-input
    """
    _fields_ = [
        ("type", wintypes.DWORD),
        ("union", INPUT_UNION)
    ]


# =============================================================================
# WINDOWS API FUNCTION DEFINITIONS
# =============================================================================

# Get references to Windows API functions
user32 = ctypes.windll.user32

# SendInput - sends input events
SendInput = user32.SendInput
SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
SendInput.restype = wintypes.UINT

# VkKeyScanW - translates character to virtual key code
VkKeyScanW = user32.VkKeyScanW
VkKeyScanW.argtypes = [wintypes.WCHAR]
VkKeyScanW.restype = ctypes.c_short

# MapVirtualKeyW - maps virtual key to scan code
MapVirtualKeyW = user32.MapVirtualKeyW
MapVirtualKeyW.argtypes = [wintypes.UINT, wintypes.UINT]
MapVirtualKeyW.restype = wintypes.UINT

# GetKeyboardLayout - gets current keyboard layout
GetKeyboardLayout = user32.GetKeyboardLayout
GetKeyboardLayout.argtypes = [wintypes.DWORD]
GetKeyboardLayout.restype = wintypes.HKL


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def _get_extra_info_ptr():
    """
    Create a pointer to our dwExtraInfo signature.
    This marks all our injected inputs for identification.
    """
    extra_info = ctypes.c_ulong(EXTRA_INFO_FLAG)
    return ctypes.pointer(extra_info)


def _vk_to_scancode(vk_code: int) -> int:
    """
    Convert virtual key code to hardware scan code.
    Uses MapVirtualKeyW for accuracy, falls back to SCANCODE_MAP.
    """
    # Try Windows API first
    scancode = MapVirtualKeyW(vk_code, MAPVK_VK_TO_VSC)
    if scancode:
        return scancode
    
    # Fallback to predefined map
    return SCANCODE_MAP.get(vk_code, 0)


def _char_to_vk(char: str) -> tuple[int, bool]:
    """
    Convert a character to its virtual key code.
    Returns (vk_code, needs_shift).
    """
    result = VkKeyScanW(char)
    
    if result == -1:
        # Character not found in current keyboard layout
        return (0, False)
    
    vk_code = result & 0xFF           # Low byte = virtual key code
    shift_state = (result >> 8) & 0xFF  # High byte = shift state
    
    needs_shift = bool(shift_state & 0x01)  # Bit 0 = Shift
    # Note: Bit 1 = Ctrl, Bit 2 = Alt (for future use)
    
    return (vk_code, needs_shift)


def _is_extended_key(vk_code: int) -> bool:
    """Check if a virtual key requires the extended key flag."""
    return vk_code in EXTENDED_KEYS


def _create_keyboard_input(scancode: int, flags: int) -> INPUT:
    """
    Create an INPUT structure for a keyboard event.
    """
    inp = INPUT()
    inp.type = INPUT_KEYBOARD
    inp.union.ki.wVk = 0              # Use scancode, not VK
    inp.union.ki.wScan = scancode
    inp.union.ki.dwFlags = flags | KEYEVENTF_SCANCODE
    inp.union.ki.time = 0
    inp.union.ki.dwExtraInfo = _get_extra_info_ptr()
    return inp


def _send_input_event(inp: INPUT) -> bool:
    """
    Send a single INPUT event.
    Returns True if successful.
    """
    result = SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))
    return result == 1


# =============================================================================
# PUBLIC API
# =============================================================================

def send_key_by_vk(vk_code: int, press: bool = True, release: bool = True) -> bool:
    """
    Send a key event by virtual key code.
    
    Args:
        vk_code: Windows virtual key code
        press: Send key press event
        release: Send key release event
    
    Returns:
        True if all events were sent successfully
    """
    scancode = _vk_to_scancode(vk_code)
    if not scancode:
        return False
    
    flags = 0
    if _is_extended_key(vk_code):
        flags |= KEYEVENTF_EXTENDEDKEY
    
    success = True
    
    if press:
        inp = _create_keyboard_input(scancode, flags)
        success = success and _send_input_event(inp)
    
    # Small delay between press and release for reliability
    if press and release:
        time.sleep(0.002)  # 2ms (increased for reliability)
    
    if release:
        inp = _create_keyboard_input(scancode, flags | KEYEVENTF_KEYUP)
        success = success and _send_input_event(inp)
    
    return success


def send_key(char: str, press: bool = True, release: bool = True) -> bool:
    """
    Send a key event for a character.
    Handles shift key automatically for uppercase/symbols.
    
    Args:
        char: Single character to type
        press: Send key press event
        release: Send key release event
    
    Returns:
        True if successful
    """
    if len(char) != 1:
        return False
    
    vk_code, needs_shift = _char_to_vk(char)
    
    if vk_code == 0:
        # Character not mappable - use Unicode input as fallback
        return send_unicode_char(char)
    
    scancode = _vk_to_scancode(vk_code)
    if not scancode:
        return send_unicode_char(char)
    
    success = True
    
    # Press Shift if needed
    if needs_shift and press:
        shift_scan = _vk_to_scancode(VK_SHIFT)
        inp = _create_keyboard_input(shift_scan, 0)
        success = success and _send_input_event(inp)
        # CRITICAL FIX: Small delay to ensure Shift is registered before the character
        time.sleep(0.002)  # 2ms delay (increased for reliability)
    
    # Send the actual key
    flags = 0
    if _is_extended_key(vk_code):
        flags |= KEYEVENTF_EXTENDEDKEY
    
    if press:
        inp = _create_keyboard_input(scancode, flags)
        success = success and _send_input_event(inp)
    
    # Small delay between press and release for reliability
    if press and release:
        time.sleep(0.002)  # 2ms (increased for reliability)
    
    if release:
        inp = _create_keyboard_input(scancode, flags | KEYEVENTF_KEYUP)
        success = success and _send_input_event(inp)
    
    # Release Shift if needed
    if needs_shift and release:
        shift_scan = _vk_to_scancode(VK_SHIFT)
        inp = _create_keyboard_input(shift_scan, KEYEVENTF_KEYUP)
        success = success and _send_input_event(inp)
    
    return success


def send_unicode_char(char: str) -> bool:
    """
    Send a character using Unicode input method.
    Fallback for characters not on the current keyboard layout.
    
    Args:
        char: Single character to send
    
    Returns:
        True if successful
    """
    if len(char) != 1:
        return False
    
    # Key down
    inp = INPUT()
    inp.type = INPUT_KEYBOARD
    inp.union.ki.wVk = 0
    inp.union.ki.wScan = ord(char)
    inp.union.ki.dwFlags = KEYEVENTF_UNICODE
    inp.union.ki.time = 0
    inp.union.ki.dwExtraInfo = _get_extra_info_ptr()
    
    success = _send_input_event(inp)
    
    # Key up
    inp.union.ki.dwFlags = KEYEVENTF_UNICODE | KEYEVENTF_KEYUP
    success = success and _send_input_event(inp)
    
    return success


def send_string(text: str, min_delay: float = None, max_delay: float = None) -> bool:
    """
    Type a string of text with human-like random delays.
    
    Args:
        text: String to type
        min_delay: Minimum delay between keystrokes (uses config default if None)
        max_delay: Maximum delay between keystrokes (uses config default if None)
    
    Returns:
        True if all characters were sent successfully
    """
    if min_delay is None:
        min_delay = TYPING_DELAY_MIN
    if max_delay is None:
        max_delay = TYPING_DELAY_MAX
    
    # CRITICAL FIX: Longer initial delay to ensure target window is fully ready
    # This prevents the first character from being dropped
    time.sleep(0.05)  # 50ms initial delay (increased from 5ms)
    
    success = True
    
    for i, char in enumerate(text):
        # Handle newlines specially
        if char == '\n':
            success = success and send_special_key(VK_RETURN)
        elif char == '\t':
            success = success and send_special_key(VK_TAB)
        else:
            success = success and send_key(char)
        
        # Add random delay between keystrokes (except for last character)
        if i < len(text) - 1:
            delay = random.uniform(min_delay, max_delay)
            
            # Add longer pause after punctuation for more natural feel
            if char in '.!?':
                delay += random.uniform(PAUSE_DELAY_MIN, PAUSE_DELAY_MAX)
            elif char in ',;:':
                delay += random.uniform(PAUSE_DELAY_MIN / 2, PAUSE_DELAY_MAX / 2)
            
            time.sleep(delay)
    
    return success


def send_backspace(count: int = 1, delay: float = None) -> bool:
    """
    Send backspace key presses.
    
    Args:
        count: Number of backspaces to send
        delay: Delay between backspaces (uses half of normal typing delay if None)
    
    Returns:
        True if all backspaces were sent successfully
    """
    if delay is None:
        delay = (TYPING_DELAY_MIN + TYPING_DELAY_MAX) / 4  # Faster than typing
    
    success = True
    
    for i in range(count):
        success = success and send_special_key(VK_BACK)
        
        if i < count - 1:
            time.sleep(delay)
    
    return success


def send_special_key(vk_code: int) -> bool:
    """
    Send a special key (Enter, Tab, Arrow keys, etc.).
    
    Args:
        vk_code: Windows virtual key code for the special key
    
    Returns:
        True if successful
    """
    return send_key_by_vk(vk_code)


def send_key_combo(keys: list[int], hold_time: float = 0.01) -> bool:
    """
    Send a key combination (e.g., Ctrl+C, Alt+Tab).
    
    Args:
        keys: List of virtual key codes to press together
        hold_time: Time to hold the keys down
    
    Returns:
        True if successful
    """
    success = True
    
    # Press all keys
    for vk in keys:
        success = success and send_key_by_vk(vk, press=True, release=False)
    
    time.sleep(hold_time)
    
    # Release all keys in reverse order
    for vk in reversed(keys):
        success = success and send_key_by_vk(vk, press=False, release=True)
    
    return success


# =============================================================================
# CONVENIENCE FUNCTIONS
# =============================================================================

def send_enter() -> bool:
    """Send Enter key."""
    return send_special_key(VK_RETURN)


def send_tab() -> bool:
    """Send Tab key."""
    return send_special_key(VK_TAB)


def send_space() -> bool:
    """Send Space key."""
    return send_special_key(VK_SPACE)


def send_arrow_left() -> bool:
    """Send Left Arrow key."""
    return send_special_key(VK_LEFT)


def send_arrow_right() -> bool:
    """Send Right Arrow key."""
    return send_special_key(VK_RIGHT)


def send_arrow_up() -> bool:
    """Send Up Arrow key."""
    return send_special_key(VK_UP)


def send_arrow_down() -> bool:
    """Send Down Arrow key."""
    return send_special_key(VK_DOWN)


def send_delete() -> bool:
    """Send Delete key."""
    return send_special_key(VK_DELETE)


def send_escape() -> bool:
    """Send Escape key."""
    return send_special_key(VK_ESCAPE)


# =============================================================================
# TESTING / DEBUG
# =============================================================================

if __name__ == "__main__":
    # Quick test - run this file directly to test basic functionality
    print("PhantomKey Input Injector Test")
    print("=" * 40)
    print("Open Notepad and place cursor there.")
    print("Test will start in 3 seconds...")
    
    time.sleep(3)
    
    print("\nTest 1: Typing 'Hello World'")
    send_string("Hello World")
    
    time.sleep(1)
    
    print("\nTest 2: Enter key")
    send_enter()
    
    print("\nTest 3: Typing with special characters")
    send_string("Testing: 123 + 456 = ?")
    
    time.sleep(1)
    
    print("\nTest 4: Backspace (5 times)")
    send_backspace(5)
    
    print("\nTest 5: Tab key")
    send_tab()
    send_string("Tabbed text")
    
    print("\n" + "=" * 40)
    print("Test complete!")
