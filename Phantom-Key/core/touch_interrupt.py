# ============================================================
# PhantomKey v6.0 - Touch Interrupt
# ============================================================
# Monitors mouse clicks to detect when user wants manual control.
# Uses WH_MOUSE_LL hook - pure Win32 implementation.
#
# Why WH_MOUSE_LL?
# - Same pattern as GhostHand's keyboard hook (consistent architecture)
# - Pure Win32 API (undetectable)
# - We only observe clicks (don't suppress), so no interference
# ============================================================

import ctypes
from ctypes import wintypes
import threading
from typing import Optional, Callable, Any
from config import (
    WH_MOUSE_LL, WM_QUIT,
    WM_LBUTTONDOWN, WM_RBUTTONDOWN, WM_MBUTTONDOWN
)

# ============================================================
# Win32 API Function Bindings
# ============================================================

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

# Hook callback function type
MOUSEHOOKPROC = ctypes.WINFUNCTYPE(
    ctypes.c_long,       # Return type (LRESULT)
    ctypes.c_int,        # nCode
    wintypes.WPARAM,     # wParam (message type)
    wintypes.LPARAM      # lParam (pointer to MSLLHOOKSTRUCT)
)

# SetWindowsHookExW: Installs a hook procedure
SetWindowsHookExW = user32.SetWindowsHookExW
SetWindowsHookExW.argtypes = [ctypes.c_int, MOUSEHOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
SetWindowsHookExW.restype = wintypes.HHOOK

# UnhookWindowsHookEx: Removes a hook procedure
UnhookWindowsHookEx = user32.UnhookWindowsHookEx
UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
UnhookWindowsHookEx.restype = wintypes.BOOL

# CallNextHookEx: Passes hook info to next hook in chain
CallNextHookEx = user32.CallNextHookEx
CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
CallNextHookEx.restype = ctypes.c_long

# GetModuleHandleW: Gets module handle
GetModuleHandleW = kernel32.GetModuleHandleW
GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
GetModuleHandleW.restype = wintypes.HMODULE

# Message loop functions
GetMessageW = user32.GetMessageW
TranslateMessage = user32.TranslateMessage
DispatchMessageW = user32.DispatchMessageW
PostThreadMessageW = user32.PostThreadMessageW

# GetCurrentThreadId
GetCurrentThreadId = kernel32.GetCurrentThreadId
GetCurrentThreadId.restype = wintypes.DWORD


class POINT(ctypes.Structure):
    """Windows POINT structure."""
    _fields_ = [
        ("x", ctypes.c_long),
        ("y", ctypes.c_long),
    ]


class MSLLHOOKSTRUCT(ctypes.Structure):
    """Structure for low-level mouse hook data."""
    _fields_ = [
        ("pt", POINT),                    # Mouse position
        ("mouseData", wintypes.DWORD),    # Mouse wheel delta or X button info
        ("flags", wintypes.DWORD),        # Event flags
        ("time", wintypes.DWORD),         # Timestamp
        ("dwExtraInfo", ctypes.POINTER(wintypes.ULONG)),  # Extra info
    ]


class MSG(ctypes.Structure):
    """Windows MSG structure for message loop."""
    _fields_ = [
        ("hwnd", wintypes.HWND),
        ("message", wintypes.UINT),
        ("wParam", wintypes.WPARAM),
        ("lParam", wintypes.LPARAM),
        ("time", wintypes.DWORD),
        ("pt", wintypes.POINT),
    ]


class TouchInterrupt:
    """
    Monitors mouse clicks to detect when user wants manual control.
    
    When a mouse click is detected, it triggers a callback that can be
    used to pause GhostHand's elastic substitution, allowing the user
    to type manually.
    
    Features:
    - Detects left, right, and middle mouse button clicks
    - Only observes clicks (does not suppress them)
    - Runs in a separate thread with its own message loop
    - Can be reset to re-enable interrupt detection
    
    Usage:
        interrupt = TouchInterrupt(on_click=my_callback)
        interrupt.start()
        # ... later ...
        interrupt.reset()  # Re-enable after processing
        # ... later ...
        interrupt.stop()
    """
    
    def __init__(self, on_click: Optional[Callable[[], None]] = None):
        """
        Initialize the touch interrupt monitor.
        
        Args:
            on_click: Callback function to call when a mouse click is detected
        """
        self._on_click = on_click
        self._hook_handle: Optional[wintypes.HHOOK] = None
        self._thread: Optional[threading.Thread] = None
        self._thread_id: Optional[int] = None
        self._running = False
        self._interrupted = False
        self._lock = threading.Lock()
        
        # Keep reference to callback to prevent garbage collection
        self._callback_ref: Any = None
    
    def start(self) -> bool:
        """
        Start the mouse click monitor in a separate thread.
        
        Returns:
            True if started successfully
        """
        if self._running:
            return False
        
        self._running = True
        self._interrupted = False
        self._thread = threading.Thread(target=self._hook_thread, daemon=True)
        self._thread.start()
        
        # Wait briefly for hook to install
        import time
        time.sleep(0.1)
        
        return self._hook_handle is not None
    
    def stop(self) -> None:
        """Stop the mouse click monitor and remove the hook."""
        if not self._running:
            return
        
        self._running = False
        
        # Post WM_QUIT to break the message loop
        if self._thread_id is not None:
            PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
        
        # Wait for thread to finish
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        
        self._thread = None
        self._thread_id = None
        self._hook_handle = None
        self._callback_ref = None
    
    def reset(self) -> None:
        """Reset the interrupt flag to detect new clicks."""
        with self._lock:
            self._interrupted = False
    
    def is_interrupted(self) -> bool:
        """Check if a mouse click has been detected since last reset."""
        with self._lock:
            return self._interrupted
    
    def _hook_thread(self) -> None:
        """
        Thread function that installs the mouse hook and runs the message loop.
        """
        # Store thread ID for posting quit message later
        self._thread_id = GetCurrentThreadId()
        
        # Create callback function
        def mouse_callback(nCode: int, wParam: int, lParam: int) -> int:
            """Low-level mouse hook callback."""
            if nCode >= 0:
                # Check for mouse button down events
                if wParam in (WM_LBUTTONDOWN, WM_RBUTTONDOWN, WM_MBUTTONDOWN):
                    self._handle_click()
            
            # Always pass to next hook (we don't suppress mouse clicks)
            return CallNextHookEx(self._hook_handle, nCode, wParam, lParam)
        
        # Store callback reference to prevent garbage collection
        self._callback_ref = MOUSEHOOKPROC(mouse_callback)
        
        # Install the hook
        h_module = GetModuleHandleW(None)
        self._hook_handle = SetWindowsHookExW(
            WH_MOUSE_LL,
            self._callback_ref,
            h_module,
            0  # Hook all threads
        )
        
        if not self._hook_handle:
            error = ctypes.get_last_error()
            print(f"⚠ Failed to install mouse hook. Error: {error}")
            self._running = False
            return
        
        print("✓ Mouse interrupt monitor active")
        
        # Message loop (required for low-level hooks to work)
        msg = MSG()
        while self._running:
            result = GetMessageW(ctypes.byref(msg), None, 0, 0)
            
            if result == 0:  # WM_QUIT
                break
            elif result == -1:  # Error
                break
            
            TranslateMessage(ctypes.byref(msg))
            DispatchMessageW(ctypes.byref(msg))
        
        # Unhook when done
        if self._hook_handle:
            UnhookWindowsHookEx(self._hook_handle)
            self._hook_handle = None
    
    def _handle_click(self) -> None:
        """Handle a mouse click event."""
        with self._lock:
            if self._interrupted:
                # Already interrupted, don't trigger again
                return
            self._interrupted = True
        
        # Call the callback if set
        if self._on_click is not None:
            # Run in separate thread to not block hook
            threading.Thread(target=self._on_click, daemon=True).start()
    
    @property
    def running(self) -> bool:
        """Check if the monitor is running."""
        return self._running
    
    @property
    def hook_handle(self) -> Optional[wintypes.HHOOK]:
        """Get the hook handle (None if not installed)."""
        return self._hook_handle
