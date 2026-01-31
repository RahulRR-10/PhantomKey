# ============================================================
# PhantomKey v6.0 - Phase 3: Manual Visual Test
# ============================================================
# Visual test for screen capture functionality.
# Uses ACTUAL Alt+C and Alt+D keyboard shortcuts.
# ============================================================

import sys
import os
import time
import ctypes
from ctypes import wintypes
import threading

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.stealth_capture import StealthPerception
from config import WH_KEYBOARD_LL, WM_KEYDOWN, WM_SYSKEYDOWN, WM_QUIT

# Virtual key codes
VK_C = 0x43
VK_D = 0x44
VK_MENU = 0x12  # Alt key


# Windows API functions with proper error handling
user32 = ctypes.WinDLL('user32', use_last_error=True)
kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)

SetWindowsHookExW = user32.SetWindowsHookExW
CallNextHookEx = user32.CallNextHookEx
UnhookWindowsHookEx = user32.UnhookWindowsHookEx
GetMessageW = user32.GetMessageW
TranslateMessage = user32.TranslateMessage
DispatchMessageW = user32.DispatchMessageW
PostThreadMessageW = user32.PostThreadMessageW
GetAsyncKeyState = user32.GetAsyncKeyState
GetCurrentThreadId = kernel32.GetCurrentThreadId
GetModuleHandleW = kernel32.GetModuleHandleW

# Define proper return types
SetWindowsHookExW.restype = wintypes.HHOOK
SetWindowsHookExW.argtypes = [ctypes.c_int, ctypes.c_void_p, wintypes.HINSTANCE, wintypes.DWORD]
CallNextHookEx.restype = ctypes.c_long
CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]

# Hook callback type - MUST return LRESULT (c_long on Windows)
HOOKPROC = ctypes.CFUNCTYPE(ctypes.c_long, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)


# Keyboard hook structure
class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", wintypes.DWORD),
        ("scanCode", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(wintypes.ULONG))
    ]


# ============================================================
# CaptureController Class
# ============================================================

class CaptureController:
    """Controller for Alt+C and Alt+D keyboard shortcuts."""
    
    def __init__(self):
        self.perception = StealthPerception(max_evidence=10)
        self.hook_handle = None
        self.hook_thread = None
        self.hook_thread_id = None
        self.running = False
        self.callback = None  # Store callback to prevent GC
    
    def is_alt_pressed(self):
        """Check if Alt key is currently pressed."""
        return GetAsyncKeyState(VK_MENU) & 0x8000 != 0
    
    def _keyboard_callback(self, nCode: int, wParam: int, lParam: int) -> int:
        """Low-level keyboard hook callback."""
        if nCode < 0:
            return CallNextHookEx(self.hook_handle, nCode, wParam, lParam)
        
        # Only process key-down events
        if wParam not in (WM_KEYDOWN, WM_SYSKEYDOWN):
            return CallNextHookEx(self.hook_handle, nCode, wParam, lParam)
        
        # Get keyboard event data
        kb_struct = ctypes.cast(lParam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
        vk_code = kb_struct.vkCode
        
        # Check for Alt+C
        if vk_code == VK_C and self.is_alt_pressed():
            print("\n📸 Alt+C detected - Capturing screenshot...")
            self.perception.add_evidence()
            count = self.perception.get_evidence_count()
            print(f"✓ Screenshot captured! Evidence stack: {count} image(s)\n")
            return 1  # Block the key
        
        # Check for Alt+D
        elif vk_code == VK_D and self.is_alt_pressed():
            print("\n🚀 Alt+D detected - Deploying evidence...")
            
            # Get ALL images (deploy_evidence auto-captures current screen too)
            images = self.perception.deploy_evidence()  # Auto-captures deploy-moment screenshot
            print(f"✓ Retrieved {len(images)} image(s) (includes deploy-moment capture)")
            
            # Save ALL images
            if images:
                import base64
                timestamp = int(time.time())
                
                print(f"\nSaving all {len(images)} images:")
                for i, img_b64 in enumerate(images):
                    filename = f"evidence_{timestamp}_{i+1}.png"
                    png_bytes = base64.b64decode(img_b64)
                    with open(filename, 'wb') as f:
                        f.write(png_bytes)
                    print(f"  ✓ Saved {filename} ({len(img_b64)} chars)")
                
                print(f"\n✓ All {len(images)} images saved!")
            
            print(f"Evidence stack is now: {self.perception.get_evidence_count()} image(s)\n")
            return 1  # Block the key
        
        # Pass to next hook
        return CallNextHookEx(self.hook_handle, nCode, wParam, lParam)
    
    def _hook_thread_main(self):
        """Thread that runs the keyboard hook message loop."""
        try:
            # Store thread ID for posting WM_QUIT later
            self.hook_thread_id = GetCurrentThreadId()
            
            # Create hook callback - store as instance variable to prevent GC
            self.callback = HOOKPROC(self._keyboard_callback)
            
            # Install hook (hMod=None and dwThreadId=0 for global hook)
            self.hook_handle = SetWindowsHookExW(
                WH_KEYBOARD_LL,
                self.callback,
                None,  # hMod - not needed for WH_KEYBOARD_LL
                0      # dwThreadId - 0 for all threads
            )
            
            if not self.hook_handle:
                error = ctypes.get_last_error()
                print(f"❌ Failed to install keyboard hook! Error code: {error}")
                return
            
            print("✓ Keyboard hook installed - listening for Alt+C and Alt+D...")
            
            # Message loop
            msg = wintypes.MSG()
            while GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
                TranslateMessage(ctypes.byref(msg))
                DispatchMessageW(ctypes.byref(msg))
        
        finally:
            # Cleanup
            if self.hook_handle:
                UnhookWindowsHookEx(self.hook_handle)
                self.hook_handle = None
    
    def start(self):
        """Start the keyboard hook."""
        if self.running:
            return
        
        self.running = True
        self.hook_thread = threading.Thread(target=self._hook_thread_main, daemon=True)
        self.hook_thread.start()
        
        # Wait for hook to be installed
        time.sleep(0.1)
    
    def stop(self):
        """Stop the keyboard hook."""
        if not self.running:
            return
        
        self.running = False
        
        # Post WM_QUIT to hook thread
        if self.hook_thread_id:
            PostThreadMessageW(self.hook_thread_id, WM_QUIT, 0, 0)
        
        # Wait for thread
        if self.hook_thread and self.hook_thread.is_alive():
            self.hook_thread.join(timeout=2.0)


# ============================================================
# Main Function
# ============================================================

def main():
    print("=" * 60)
    print("PhantomKey v6.0 - Phase 3: Manual Capture Test")
    print("=" * 60)
    print()
    print("LIVE KEYBOARD SHORTCUTS:")
    print()
    print("  Alt+C  = Capture screenshot and add to evidence stack")
    print("  Alt+D  = Deploy all evidence (auto-saves first image)")
    print("  Ctrl+C = Quit")
    print()
    print("=" * 60)
    print()
    
    # Create controller
    controller = CaptureController()
    
    print(f"✓ Evidence stack ready (max: 10 images)")
    print()
    print("Starting keyboard hook...")
    
    # Start the hook
    controller.start()
    
    print("Press Alt+C to capture, Alt+D to deploy. Press Ctrl+C to quit.\n")
    
    try:
        # Keep main thread alive
        while controller.running:
            time.sleep(0.1)
    
    except KeyboardInterrupt:
        print("\n👋 Interrupted by user")
    
    finally:
        # Cleanup
        controller.stop()
        print("✓ Keyboard hook removed")


if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
