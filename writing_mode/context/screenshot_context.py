"""
Screenshot Context Capture

Captures screenshots and extracts context for Writing Mode.
Uses PIL/mss for capture and optional OCR for text extraction.
"""

import os
import time
import tempfile
from typing import Optional
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class CapturedContext:
    """Stores captured screenshot context."""
    image_path: str
    extracted_text: Optional[str] = None
    timestamp: float = field(default_factory=time.time)
    window_title: Optional[str] = None
    screen_region: Optional[tuple] = None  # (x, y, width, height)
    
    def is_valid(self, max_age_seconds: float = 300) -> bool:
        """Check if context is still valid."""
        return (time.time() - self.timestamp) < max_age_seconds


class ScreenshotCapture:
    """
    Handles screenshot capture and context extraction.
    
    Features:
    - Full screen or region capture
    - Optional OCR text extraction
    - Window title detection
    - Toast notification support
    """
    
    def __init__(self, save_directory: Optional[str] = None):
        """
        Initialize screenshot capture.
        
        Args:
            save_directory: Directory to save screenshots. 
                           Uses temp directory if not specified.
        """
        self.save_directory = save_directory or tempfile.gettempdir()
        self._ensure_directory()
    
    def _ensure_directory(self):
        """Ensure the save directory exists."""
        os.makedirs(self.save_directory, exist_ok=True)
    
    def _generate_filename(self) -> str:
        """Generate a unique filename for the screenshot."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"phantomkey_context_{timestamp}.png"
    
    def _get_active_window_title(self) -> Optional[str]:
        """Get the title of the currently active window."""
        try:
            import ctypes
            from ctypes import wintypes
            
            user32 = ctypes.windll.user32
            hwnd = user32.GetForegroundWindow()
            
            length = user32.GetWindowTextLengthW(hwnd)
            buffer = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buffer, length + 1)
            
            return buffer.value if buffer.value else None
        except Exception:
            return None
    
    def capture_full_screen(self) -> Optional[str]:
        """
        Capture full screen screenshot.
        
        Returns:
            Path to saved screenshot or None on failure.
        """
        try:
            import mss
            
            with mss.mss() as sct:
                # Capture primary monitor
                monitor = sct.monitors[1]  # Primary monitor
                screenshot = sct.grab(monitor)
                
                # Save to file
                filename = self._generate_filename()
                filepath = os.path.join(self.save_directory, filename)
                
                # Convert to PIL Image and save
                from PIL import Image
                img = Image.frombytes("RGB", screenshot.size, screenshot.bgra, "raw", "BGRX")
                img.save(filepath, "PNG")
                
                return filepath
                
        except ImportError as e:
            print(f"Screenshot capture requires 'mss' and 'Pillow': {e}")
            return None
        except Exception as e:
            print(f"Error capturing screenshot: {e}")
            return None
    
    def capture_region(self, x: int, y: int, width: int, height: int) -> Optional[str]:
        """
        Capture a specific screen region.
        
        Args:
            x, y: Top-left corner coordinates
            width, height: Dimensions of the region
            
        Returns:
            Path to saved screenshot or None on failure.
        """
        try:
            import mss
            
            with mss.mss() as sct:
                region = {"left": x, "top": y, "width": width, "height": height}
                screenshot = sct.grab(region)
                
                filename = self._generate_filename()
                filepath = os.path.join(self.save_directory, filename)
                
                from PIL import Image
                img = Image.frombytes("RGB", screenshot.size, screenshot.bgra, "raw", "BGRX")
                img.save(filepath, "PNG")
                
                return filepath
                
        except Exception as e:
            print(f"Error capturing region: {e}")
            return None
    
    def extract_text_from_image(self, image_path: str) -> Optional[str]:
        """
        Extract text from image using OCR.
        
        Args:
            image_path: Path to the image file
            
        Returns:
            Extracted text or None if OCR fails/unavailable.
        """
        try:
            import pytesseract
            from PIL import Image
            
            img = Image.open(image_path)
            text = pytesseract.image_to_string(img)
            
            return text.strip() if text.strip() else None
            
        except ImportError:
            # OCR not available, that's okay
            return None
        except Exception as e:
            print(f"OCR error: {e}")
            return None
    
    def capture_context(self, extract_text: bool = True) -> Optional[CapturedContext]:
        """
        Capture full context including screenshot and optional OCR.
        
        Args:
            extract_text: Whether to attempt OCR text extraction
            
        Returns:
            CapturedContext object or None on failure.
        """
        # Get window title before capture
        window_title = self._get_active_window_title()
        
        # Capture screenshot
        image_path = self.capture_full_screen()
        if not image_path:
            return None
        
        # Optional text extraction
        extracted_text = None
        if extract_text:
            extracted_text = self.extract_text_from_image(image_path)
        
        return CapturedContext(
            image_path=image_path,
            extracted_text=extracted_text,
            window_title=window_title
        )


# Global instance
_capture = ScreenshotCapture()


def capture_screenshot_context(extract_text: bool = True) -> Optional[CapturedContext]:
    """
    Convenience function to capture screenshot context.
    
    Args:
        extract_text: Whether to attempt OCR text extraction
        
    Returns:
        CapturedContext object or None on failure.
    """
    return _capture.capture_context(extract_text=extract_text)


# For testing
if __name__ == "__main__":
    print("Capturing screenshot in 3 seconds...")
    time.sleep(3)
    
    context = capture_screenshot_context()
    if context:
        print(f"Screenshot saved: {context.image_path}")
        print(f"Window title: {context.window_title}")
        if context.extracted_text:
            print(f"Extracted text preview: {context.extracted_text[:200]}...")
    else:
        print("Failed to capture context")
