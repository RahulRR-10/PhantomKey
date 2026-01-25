# ============================================================
# PhantomKey v6.0 - Cursor Locator Module
# ============================================================
# Uses Win32 API (GetGUIThreadInfo) to find the exact text caret
# coordinates for the "Visual Beacon" feature.
#
# CRITICAL: Includes DPI Awareness fix for High-DPI screens.
# Without SetProcessDpiAwareness(1), coordinates will be wrong
# on laptops and monitors with scaling > 100%.
# ============================================================

import ctypes
from ctypes import wintypes
import time


# ============================================================
# Win32 Structure for GetGUIThreadInfo
# ============================================================

class GUITHREADINFO(ctypes.Structure):
    """
    Structure containing GUI thread information including caret position.
    Used by GetGUIThreadInfo to retrieve the text cursor location.
    """
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("hwndActive", wintypes.HWND),
        ("hwndFocus", wintypes.HWND),
        ("hwndCapture", wintypes.HWND),
        ("hwndMenuOwner", wintypes.HWND),
        ("hwndMoveSize", wintypes.HWND),
        ("hwndCaret", wintypes.HWND),
        ("rcCaret", wintypes.RECT)
    ]


# ============================================================
# DPI Awareness Initialization
# ============================================================

def _init_dpi_awareness():
    """
    Force system to give us physical pixels, not logical ones.
    
    CRITICAL: Without this, coordinates will be wrong on High-DPI
    screens (laptops with 125%, 150%, 200% scaling).
    
    SetProcessDpiAwareness values:
    - 0: DPI_AWARENESS_UNAWARE
    - 1: DPI_AWARENESS_SYSTEM_AWARE (what we need)
    - 2: DPI_AWARENESS_PER_MONITOR_AWARE
    """
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        # Fallback for older Windows versions
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


# Initialize DPI awareness on module load
_init_dpi_awareness()


# ============================================================
# Main Function: Get Cursor Position
# ============================================================

def get_cursor_position():
    """
    Returns (x, y, w, h) of the text cursor in physical screen pixels.
    
    Uses GetGUIThreadInfo to find the caret (text cursor) in the
    currently focused window.
    
    Returns:
        tuple: (x, y, width, height) of the caret in screen coordinates
        None: If no caret is found (e.g., no text input focused)
    
    Note: The coordinates are in physical screen pixels after DPI
    awareness is set. This ensures the red box is drawn correctly
    on High-DPI displays.
    """
    gui_info = GUITHREADINFO()
    gui_info.cbSize = ctypes.sizeof(GUITHREADINFO)
    
    # Get info for the foreground window (where the user is typing)
    hwnd = ctypes.windll.user32.GetForegroundWindow()
    tid = ctypes.windll.user32.GetWindowThreadProcessId(hwnd, None)
    
    success = ctypes.windll.user32.GetGUIThreadInfo(tid, ctypes.byref(gui_info))
    
    if success and gui_info.hwndCaret:
        # Convert caret client coordinates to screen coordinates
        point = wintypes.POINT(gui_info.rcCaret.left, gui_info.rcCaret.top)
        ctypes.windll.user32.ClientToScreen(gui_info.hwndCaret, ctypes.byref(point))
        
        width = gui_info.rcCaret.right - gui_info.rcCaret.left
        height = gui_info.rcCaret.bottom - gui_info.rcCaret.top
        
        return (point.x, point.y, width, height)
    
    return None


# ============================================================
# Context Extraction: Get Text Around Cursor
# ============================================================

def get_cursor_context():
    """
    Attempts to extract text context around the cursor position.
    
    Strategy: Use keyboard simulation to:
    1. Select all (Ctrl+A) - BACKUP clipboard first
    2. Copy (Ctrl+C)
    3. Read clipboard
    4. Restore original clipboard
    5. Press End to deselect and restore cursor
    
    Returns:
        str: The text content of the current editor, or None if failed
    """
    try:
        import win32clipboard
        import win32con
        
        # Backup current clipboard
        win32clipboard.OpenClipboard()
        try:
            old_clipboard = win32clipboard.GetClipboardData(win32con.CF_UNICODETEXT)
        except:
            old_clipboard = ""
        win32clipboard.CloseClipboard()
        
        # Send Ctrl+A (select all)
        from utils.input_injector import send_virtual_key
        from config import VK_CONTROL
        
        # This is risky - it modifies user's selection
        # For now, return None and rely on visual beacon
        return None
        
    except Exception as e:
        return None


# ============================================================
# Test Function
# ============================================================
# ============================================================

if __name__ == "__main__":
    import time
    
    print("Cursor Locator Test")
    print("=" * 40)
    print("Click in a text editor and watch the coordinates update...")
    print("Press Ctrl+C to exit.\n")
    
    try:
        while True:
            pos = get_cursor_position()
            if pos:
                x, y, w, h = pos
                print(f"Caret Position: x={x}, y={y}, w={w}, h={h}")
            else:
                print("No caret found (click in a text field)")
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nTest ended.")
