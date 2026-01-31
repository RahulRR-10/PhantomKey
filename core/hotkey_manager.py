# ============================================================
# PhantomKey v6.0 - Hotkey Manager
# ============================================================
# Manages global hotkeys using Win32 RegisterHotKey API.
# Pure Win32 implementation - no third-party libraries.
#
# Why RegisterHotKey?
# - Official Windows API for global hotkeys
# - OS handles key combination detection
# - No hook installation needed (cleaner than WH_KEYBOARD_LL)
# - Doesn't interfere with GhostHand's keyboard hook
# ============================================================

import ctypes
from ctypes import wintypes
import threading
from typing import Optional, Callable, Dict
from config import (
    WM_HOTKEY, WM_QUIT,
    MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_NOREPEAT,
    VK_C, VK_D, VK_K, VK_OEM_4, VK_OEM_6
)

# ============================================================
# Win32 API Function Bindings
# ============================================================

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

# RegisterHotKey: Registers a system-wide hotkey
RegisterHotKey = user32.RegisterHotKey
RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
RegisterHotKey.restype = wintypes.BOOL

# UnregisterHotKey: Unregisters a hotkey
UnregisterHotKey = user32.UnregisterHotKey
UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
UnregisterHotKey.restype = wintypes.BOOL

# Message loop functions
GetMessageW = user32.GetMessageW
TranslateMessage = user32.TranslateMessage
DispatchMessageW = user32.DispatchMessageW
PostThreadMessageW = user32.PostThreadMessageW

# GetCurrentThreadId
GetCurrentThreadId = kernel32.GetCurrentThreadId
GetCurrentThreadId.restype = wintypes.DWORD

# MSG structure for message loop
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


class HotkeyManager:
    """
    Manages global hotkeys using Win32 RegisterHotKey API.
    
    Hotkeys:
    - Ctrl+Alt+[: Add evidence (capture screenshot)
    - Ctrl+Alt+]: Deploy AI solution
    - Ctrl+Shift+K: Kill switch (emergency stop)
    
    Usage:
        manager = HotkeyManager()
        manager.register(HotkeyManager.HOTKEY_ADD_EVIDENCE, MOD_CONTROL | MOD_ALT, VK_OEM_4, on_capture)
        manager.register(HotkeyManager.HOTKEY_DEPLOY, MOD_CONTROL | MOD_ALT, VK_OEM_6, on_deploy)
        manager.register(HotkeyManager.HOTKEY_KILL, MOD_CONTROL | MOD_SHIFT, VK_K, on_kill)
        manager.start()
        # ... later ...
        manager.stop()
    """
    
    # Hotkey IDs (unique identifiers for each hotkey)
    HOTKEY_ADD_EVIDENCE = 1
    HOTKEY_DEPLOY = 2
    HOTKEY_KILL = 3
    HOTKEY_ERROR_CORRECT = 4
    
    def __init__(self):
        """Initialize the hotkey manager."""
        self._callbacks: Dict[int, Callable[[], None]] = {}
        self._registered_hotkeys: Dict[int, tuple] = {}  # id -> (modifiers, vk)
        self._thread: Optional[threading.Thread] = None
        self._thread_id: Optional[int] = None
        self._running = False
        self._lock = threading.Lock()
    
    def register(self, hotkey_id: int, modifiers: int, vk: int, 
                 callback: Callable[[], None]) -> bool:
        """
        Register a hotkey with its callback.
        
        Args:
            hotkey_id: Unique identifier for the hotkey (use class constants)
            modifiers: Modifier keys (MOD_ALT, MOD_CONTROL, MOD_SHIFT)
            vk: Virtual key code (VK_C, VK_D, VK_K, etc.)
            callback: Function to call when hotkey is pressed
            
        Returns:
            True if registration info stored (actual registration happens in thread)
        """
        with self._lock:
            self._callbacks[hotkey_id] = callback
            self._registered_hotkeys[hotkey_id] = (modifiers | MOD_NOREPEAT, vk)
            return True
    
    def unregister(self, hotkey_id: int) -> bool:
        """
        Unregister a hotkey.
        
        Args:
            hotkey_id: The hotkey ID to unregister
            
        Returns:
            True if successfully unregistered
        """
        with self._lock:
            if hotkey_id in self._callbacks:
                del self._callbacks[hotkey_id]
            if hotkey_id in self._registered_hotkeys:
                del self._registered_hotkeys[hotkey_id]
                # If thread is running, we need to unregister from Windows
                # This is handled when stop() is called
            return True
    
    def start(self) -> bool:
        """
        Start the hotkey manager in a separate thread.
        
        Returns:
            True if started successfully
        """
        if self._running:
            return False
        
        self._running = True
        self._thread = threading.Thread(target=self._message_loop, daemon=True)
        self._thread.start()
        
        # Wait briefly for thread to start and register hotkeys
        import time
        time.sleep(0.1)
        
        return True
    
    def stop(self) -> None:
        """Stop the hotkey manager and unregister all hotkeys."""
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
    
    def _message_loop(self) -> None:
        """
        Windows message loop for receiving hotkey messages.
        Runs in a separate thread.
        """
        # Store thread ID for posting quit message later
        self._thread_id = GetCurrentThreadId()
        
        # Register all hotkeys with Windows
        for hotkey_id, (modifiers, vk) in self._registered_hotkeys.items():
            success = RegisterHotKey(None, hotkey_id, modifiers, vk)
            if not success:
                error = ctypes.get_last_error()
                print(f"⚠ Failed to register hotkey {hotkey_id}. Error: {error}")
            else:
                # Log the registered hotkey
                mod_str = []
                if modifiers & MOD_CONTROL:
                    mod_str.append("Ctrl")
                if modifiers & MOD_SHIFT:
                    mod_str.append("Shift")
                if modifiers & MOD_ALT:
                    mod_str.append("Alt")
                key_names = {VK_C: 'C', VK_D: 'D', VK_K: 'K'}
                key_name = key_names.get(vk, hex(vk))
                print(f"✓ Registered hotkey: {'+'.join(mod_str)}+{key_name}")
        
        # Message loop
        msg = MSG()
        while self._running:
            # GetMessageW blocks until a message is received
            # Returns 0 for WM_QUIT, -1 for error, positive for other messages
            result = GetMessageW(ctypes.byref(msg), None, 0, 0)
            
            if result == 0:  # WM_QUIT
                break
            elif result == -1:  # Error
                break
            
            # Check for hotkey message
            if msg.message == WM_HOTKEY:
                hotkey_id = msg.wParam
                self._handle_hotkey(hotkey_id)
            
            TranslateMessage(ctypes.byref(msg))
            DispatchMessageW(ctypes.byref(msg))
        
        # Unregister all hotkeys when loop exits
        for hotkey_id in self._registered_hotkeys.keys():
            UnregisterHotKey(None, hotkey_id)
    
    def _handle_hotkey(self, hotkey_id: int) -> None:
        """
        Handle a hotkey press by calling its callback.
        
        Args:
            hotkey_id: The ID of the hotkey that was pressed
        """
        callback = self._callbacks.get(hotkey_id)
        if callback is not None:
            # Run callback in a separate thread to not block message loop
            threading.Thread(target=callback, daemon=True).start()
    
    @property
    def running(self) -> bool:
        """Check if the hotkey manager is running."""
        return self._running


# ============================================================
# Convenience Functions
# ============================================================

def create_default_hotkey_manager(
    on_capture: Callable[[], None],
    on_deploy: Callable[[], None],
    on_kill: Callable[[], None]
) -> HotkeyManager:
    """
    Create a hotkey manager with the default PhantomKey hotkeys.
    
    Args:
        on_capture: Callback for Ctrl+Alt+[ (capture evidence)
        on_deploy: Callback for Ctrl+Alt+] (deploy solution)
        on_kill: Callback for Ctrl+Shift+K (kill switch)
        
    Returns:
        Configured HotkeyManager instance (not started)
    """
    manager = HotkeyManager()
    
    # Ctrl+Alt+[: Capture evidence
    manager.register(
        HotkeyManager.HOTKEY_ADD_EVIDENCE,
        MOD_CONTROL | MOD_ALT,
        VK_OEM_4,
        on_capture
    )
    
    # Ctrl+Alt+]: Deploy solution
    manager.register(
        HotkeyManager.HOTKEY_DEPLOY,
        MOD_CONTROL | MOD_ALT,
        VK_OEM_6,
        on_deploy
    )
    
    # Ctrl+Shift+K: Kill switch
    manager.register(
        HotkeyManager.HOTKEY_KILL,
        MOD_CONTROL | MOD_SHIFT,
        VK_K,
        on_kill
    )
    
    return manager
