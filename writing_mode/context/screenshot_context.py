"""
Screenshot Context Capture

Simple screenshot capture using mss (same as PhantomKey).
No OCR or complex processing - just fast, reliable capture.
"""

import mss
import mss.tools
import base64
import io
import threading
from dataclasses import dataclass, field
from typing import Optional
from datetime import datetime


@dataclass
class CapturedContext:
    """Context captured from screenshot."""
    image_b64: str  # Base64-encoded PNG
    timestamp: datetime = field(default_factory=datetime.now)
    window_title: Optional[str] = None


class ScreenshotCapture:
    """
    Fast screenshot capture using mss.
    
    Same approach as PhantomKey's stealth_capture.py for consistency.
    """
    
    def __init__(self):
        pass
    
    def _get_mss(self):
        """Get a fresh mss instance for thread safety."""
        return mss.mss()
    
    def capture_to_base64(self) -> str:
        """
        Capture the entire primary monitor and encode as base64.
        
        Returns:
            Base64-encoded PNG string
        """
        with self._get_mss() as sct:
            # Monitor 1 is the primary monitor
            monitor = sct.monitors[1]
            screenshot = sct.grab(monitor)
            
            # Convert to PNG bytes
            png_bytes = mss.tools.to_png(screenshot.rgb, screenshot.size)
            b64_string = base64.b64encode(png_bytes).decode('utf-8')
            return b64_string
    
    def capture_context(self) -> Optional[CapturedContext]:
        """
        Capture screen context.
        
        Returns:
            CapturedContext with base64 image, or None on error
        """
        try:
            # Get window title (optional)
            window_title = self._get_active_window_title()
            
            # Capture screenshot
            image_b64 = self.capture_to_base64()
            
            return CapturedContext(
                image_b64=image_b64,
                window_title=window_title
            )
        except Exception as e:
            print(f"Screenshot capture error: {e}")
            return None
    
    def _get_active_window_title(self) -> Optional[str]:
        """Get the active window title (Windows only)."""
        try:
            import ctypes
            user32 = ctypes.windll.user32
            hwnd = user32.GetForegroundWindow()
            length = user32.GetWindowTextLengthW(hwnd)
            buffer = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buffer, length + 1)
            return buffer.value if buffer.value else None
        except:
            return None


# Global instance
_capture = ScreenshotCapture()


def capture_screenshot_context() -> Optional[CapturedContext]:
    """
    Convenience function to capture screenshot context.
    
    Returns:
        CapturedContext or None on error
    """
    return _capture.capture_context()


def capture_to_base64() -> Optional[str]:
    """
    Convenience function to capture screenshot as base64.
    
    Returns:
        Base64 string or None on error
    """
    try:
        return _capture.capture_to_base64()
    except Exception as e:
        print(f"Screenshot error: {e}")
        return None


# For testing
if __name__ == "__main__":
    print("Capturing screenshot...")
    ctx = capture_screenshot_context()
    if ctx:
        print(f"✓ Captured: {len(ctx.image_b64)} chars base64")
        print(f"  Window: {ctx.window_title}")
        print(f"  Time: {ctx.timestamp}")
    else:
        print("✗ Capture failed")
