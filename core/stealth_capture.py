# ============================================================
# PhantomKey v6.0 - Stealth Screen Capture Module
# ============================================================
# Provides stealthy screen capture using mss library.
# MSS (Multiple Screen Shot) uses native APIs and doesn't
# trigger common GetDC hooks that some monitoring tools watch.
#
# Components:
# - ScreenCapture: Low-level capture using mss
# - EvidenceStack: Thread-safe FIFO stack for captured images
# - StealthPerception: Controller for Ctrl+Alt+[/Ctrl+Alt+] workflow
# ============================================================

import mss
import mss.tools
import base64
import threading
import io
from PIL import Image
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ============================================================
# ScreenCapture Class
# ============================================================

class ScreenCapture:
    """
    Low-level screen capture using mss library.
    
    MSS is preferred over pyautogui/PIL.ImageGrab because:
    - It uses native Windows APIs (GDI)
    - Faster capture (doesn't go through higher-level abstractions)
    - Less likely to trigger monitoring hooks
    - Supports multi-monitor setups
    """

    def __init__(self):
        # Note: mss.mss() should be created fresh for each capture
        # to avoid issues with multi-threading
        pass

    def _get_mss(self):
        """Get a fresh mss instance for thread safety."""
        return mss.mss()

    def capture_full(self) -> bytes:
        """
        Capture the entire primary monitor.
        
        Returns:
            PNG image as bytes
        """
        with self._get_mss() as sct:
            # Monitor 1 is the primary monitor (monitor 0 is "all monitors combined")
            monitor = sct.monitors[1]
            screenshot = sct.grab(monitor)
            
            # Convert to PNG bytes
            png_bytes = mss.tools.to_png(screenshot.rgb, screenshot.size)
            return png_bytes

    def capture_region(self, x: int, y: int, w: int, h: int) -> bytes:
        """
        Capture a specific region of the screen.
        
        Args:
            x: Left coordinate
            y: Top coordinate
            w: Width
            h: Height
            
        Returns:
            PNG image as bytes
        """
        with self._get_mss() as sct:
            region = {
                "left": x,
                "top": y,
                "width": w,
                "height": h
            }
            screenshot = sct.grab(region)
            
            # Convert to PNG bytes
            png_bytes = mss.tools.to_png(screenshot.rgb, screenshot.size)
            return png_bytes

    def capture_to_base64(self) -> str:
        """
        Capture the entire primary monitor and encode as base64.
        
        This is the format needed for OpenAI Vision API.
        
        NEW: Draws a Visual Beacon (bright red box + arrow + label) around 
        the text cursor position to help the AI locate where to perform 
        surgical edits. The annotation is VERY prominent to ensure the LLM
        understands exactly where typing will begin.
        
        Returns:
            Base64-encoded PNG string
        """
        # 1. Capture Screen
        with self._get_mss() as sct:
            monitor = sct.monitors[1]
            screenshot = sct.grab(monitor)
            img = Image.frombytes("RGB", screenshot.size, screenshot.bgra, "raw", "BGRX")
        
        # 2. THE VISUAL BEACON - Draw prominent cursor indicator
        from utils.cursor_locator import get_cursor_position
        from PIL import ImageDraw, ImageFont
        
        cursor = get_cursor_position()
        if cursor:
            x, y, w, h = cursor
            draw = ImageDraw.Draw(img)
            
            # A. Draw a thick red box around the cursor
            draw.rectangle(
                [x - 5, y - 5, x + w + 5, y + h + 5],
                outline="#FF0000",
                width=5
            )
            
            # B. Draw an arrow pointing to the cursor (from the left)
            arrow_start_x = x - 80
            arrow_end_x = x - 10
            arrow_y = y + h // 2
            
            # Arrow line
            draw.line(
                [(arrow_start_x, arrow_y), (arrow_end_x, arrow_y)],
                fill="#FF0000",
                width=4
            )
            # Arrow head
            draw.polygon(
                [(arrow_end_x, arrow_y), 
                 (arrow_end_x - 15, arrow_y - 10), 
                 (arrow_end_x - 15, arrow_y + 10)],
                fill="#FF0000"
            )
            
            # C. Draw label text "START HERE >>>"
            try:
                # Try to use a larger font
                font = ImageFont.truetype("arial.ttf", 20)
            except:
                font = ImageFont.load_default()
            
            label = "TYPE HERE >>>"
            label_x = arrow_start_x - 130
            label_y = arrow_y - 12
            
            # Draw text background for visibility
            bbox = draw.textbbox((label_x, label_y), label, font=font)
            draw.rectangle(
                [bbox[0] - 3, bbox[1] - 3, bbox[2] + 3, bbox[3] + 3],
                fill="#FFFF00"  # Yellow background
            )
            draw.text((label_x, label_y), label, fill="#FF0000", font=font)
        
        # 3. Convert to Base64
        buffered = io.BytesIO()
        img.save(buffered, format="PNG")
        b64_string = base64.b64encode(buffered.getvalue()).decode('utf-8')
        return b64_string

    def capture_region_to_base64(self, x: int, y: int, w: int, h: int) -> str:
        """
        Capture a specific region and encode as base64.
        
        Args:
            x: Left coordinate
            y: Top coordinate
            w: Width
            h: Height
            
        Returns:
            Base64-encoded PNG string
        """
        png_bytes = self.capture_region(x, y, w, h)
        b64_string = base64.b64encode(png_bytes).decode('utf-8')
        return b64_string

    def save_capture(self, filepath: str) -> None:
        """
        Capture and save to file (for debugging).
        
        Args:
            filepath: Path to save the PNG file
        """
        png_bytes = self.capture_full()
        with open(filepath, 'wb') as f:
            f.write(png_bytes)


# ============================================================
# EvidenceStack Class
# ============================================================

class EvidenceStack:
    """
    Thread-safe FIFO stack for storing captured screenshots.
    
    Used to accumulate evidence (screenshots) between Ctrl+Alt+[ presses,
    then flush all at once when Ctrl+Alt+] is pressed.
    
    FIFO behavior: When max_size is reached, oldest images are evicted.
    """

    def __init__(self, max_size: int = 10):
        """
        Initialize the evidence stack.
        
        Args:
            max_size: Maximum number of images to store (default: 10)
        """
        self.stack = []            # List of base64 images
        self.max_size = max_size
        self.lock = threading.Lock()

    def push(self, image_b64: str) -> None:
        """
        Add a new image to the stack.
        
        If stack is at max capacity, the oldest image is evicted (FIFO).
        
        Args:
            image_b64: Base64-encoded image string
        """
        with self.lock:
            self.stack.append(image_b64)
            
            # Enforce max size - remove oldest if over capacity
            while len(self.stack) > self.max_size:
                self.stack.pop(0)  # Remove oldest (first) element

    def flush(self) -> list[str]:
        """
        Return all images and clear the stack.
        
        Returns:
            List of base64-encoded image strings
        """
        with self.lock:
            images = self.stack.copy()
            self.stack.clear()
            return images

    def peek(self) -> list[str]:
        """
        Return all images without clearing the stack.
        
        Returns:
            List of base64-encoded image strings
        """
        with self.lock:
            return self.stack.copy()

    def is_empty(self) -> bool:
        """
        Check if the stack is empty.
        
        Returns:
            True if no images in stack
        """
        with self.lock:
            return len(self.stack) == 0

    def clear(self) -> None:
        """Clear all images from the stack."""
        with self.lock:
            self.stack.clear()

    def size(self) -> int:
        """
        Get the current number of images in the stack.
        
        Returns:
            Number of images
        """
        with self.lock:
            return len(self.stack)


# ============================================================
# StealthPerception Controller
# ============================================================

class StealthPerception:
    """
    Controller for the screen capture workflow.
    
    Workflow:
    1. User presses Ctrl+Alt+[ → add_evidence() captures and stores screenshot
    2. User can press Ctrl+Alt+[ multiple times to accumulate evidence
    3. User presses Ctrl+Alt+] → deploy_evidence() returns all images and clears stack
    4. If stack is empty on Ctrl+Alt+], auto-capture current screen
    """

    def __init__(self, max_evidence: int = 10):
        """
        Initialize the perception controller.
        
        Args:
            max_evidence: Maximum number of screenshots to store
        """
        self.capture = ScreenCapture()
        self.evidence = EvidenceStack(max_size=max_evidence)

    def add_evidence(self) -> None:
        """
        Ctrl+Alt+[ handler: Capture current screen and add to evidence stack.
        
        This is called when user presses Ctrl+Alt+[ to capture a screenshot
        that will be sent to the AI when Ctrl+Alt+] is pressed.
        """
        img_b64 = self.capture.capture_to_base64()
        self.evidence.push(img_b64)

    def deploy_evidence(self, capture_on_deploy: bool = True) -> list[str]:
        """
        Ctrl+Alt+] handler: Get all evidence images for AI processing.
        
        By default, captures a new screenshot at deploy time before flushing.
        This ensures the AI has the current state plus all previously captured images.
        
        Args:
            capture_on_deploy: If True, capture current screen before flushing (default: True)
        
        Returns:
            List of base64-encoded image strings
        """
        # Optionally capture current screen at deploy moment
        if capture_on_deploy:
            img_b64 = self.capture.capture_to_base64()
            self.evidence.push(img_b64)
        
        # If still empty (capture_on_deploy=False and no previous captures), auto-capture
        if self.evidence.is_empty():
            img_b64 = self.capture.capture_to_base64()
            return [img_b64]
        
        return self.evidence.flush()

    def get_evidence_count(self) -> int:
        """
        Get the number of screenshots currently stored.
        
        Returns:
            Number of screenshots in evidence stack
        """
        return self.evidence.size()

    def clear_evidence(self) -> None:
        """Clear all stored evidence without deploying."""
        self.evidence.clear()

    def has_evidence(self) -> bool:
        """
        Check if there is any evidence stored.
        
        Returns:
            True if evidence stack has images
        """
        return not self.evidence.is_empty()
