"""
Toast Notification Utility

Simple toast notifications for Writing Mode feedback.
"""

import tkinter as tk
from typing import Optional
import threading
import time


class Toast:
    """
    Simple toast notification that appears and fades away.
    """
    
    def __init__(self):
        self._window: Optional[tk.Toplevel] = None
        self._timer: Optional[threading.Timer] = None
    
    def _get_screen_position(self) -> tuple:
        """Get position for toast (bottom right)."""
        try:
            # Create temp root to get screen dimensions
            temp = tk.Tk()
            temp.withdraw()
            width = temp.winfo_screenwidth()
            height = temp.winfo_screenheight()
            temp.destroy()
            
            # Position at bottom right with padding
            x = width - 320
            y = height - 100
            return x, y
        except:
            return 1600, 900
    
    def show(self, message: str, duration_ms: int = 2000, 
             bg_color: str = "#1e1e2e", fg_color: str = "#cdd6f4",
             icon: str = "✓"):
        """
        Show a toast notification.
        
        Args:
            message: Text to display
            duration_ms: How long to show toast
            bg_color: Background color
            fg_color: Text color
            icon: Icon/emoji to show
        """
        # Cancel any existing toast
        self.hide()
        
        # Create window
        self._window = tk.Tk()
        self._window.withdraw()
        
        # Configure window
        self._window.overrideredirect(True)
        self._window.attributes("-topmost", True)
        self._window.attributes("-alpha", 0.95)
        self._window.configure(bg=bg_color)
        
        # Position
        x, y = self._get_screen_position()
        self._window.geometry(f"300x50+{x}+{y}")
        
        # Content frame with border effect
        frame = tk.Frame(self._window, bg="#89b4fa")
        frame.pack(fill="both", expand=True)
        
        inner = tk.Frame(frame, bg=bg_color)
        inner.pack(fill="both", expand=True, padx=2, pady=2)
        
        # Icon
        icon_label = tk.Label(
            inner,
            text=icon,
            font=("Segoe UI Emoji", 16),
            bg=bg_color,
            fg="#a6e3a1"  # Green for success
        )
        icon_label.pack(side="left", padx=(15, 10), pady=10)
        
        # Message
        msg_label = tk.Label(
            inner,
            text=message,
            font=("Segoe UI", 11),
            bg=bg_color,
            fg=fg_color
        )
        msg_label.pack(side="left", pady=10)
        
        # Show window
        self._window.deiconify()
        self._window.update()
        
        # Schedule hide
        self._timer = threading.Timer(
            duration_ms / 1000.0,
            self._fade_out
        )
        self._timer.start()
    
    def _fade_out(self):
        """Fade out and close the toast."""
        if self._window:
            try:
                # Quick fade
                for alpha in [0.8, 0.6, 0.4, 0.2, 0]:
                    self._window.attributes("-alpha", alpha)
                    self._window.update()
                    time.sleep(0.03)
                
                self._window.destroy()
            except:
                pass
            finally:
                self._window = None
    
    def hide(self):
        """Immediately hide the toast."""
        if self._timer:
            self._timer.cancel()
            self._timer = None
        
        if self._window:
            try:
                self._window.destroy()
            except:
                pass
            self._window = None


# Global toast instance
_toast = Toast()


def show_toast(message: str, duration_ms: int = 2000, icon: str = "✓"):
    """
    Show a toast notification.
    
    Args:
        message: Text to display
        duration_ms: How long to show
        icon: Icon/emoji to show
    """
    def _show():
        try:
            _toast.show(message, duration_ms, icon=icon)
            # Keep alive for duration
            time.sleep(duration_ms / 1000.0 + 0.5)
        except Exception as e:
            print(f"Toast error: {e}")
    
    # Run in thread to not block
    thread = threading.Thread(target=_show, daemon=True)
    thread.start()


def show_success(message: str):
    """Show a success toast."""
    show_toast(message, icon="✓")


def show_error(message: str):
    """Show an error toast."""
    show_toast(message, duration_ms=3000, icon="✗")


def show_info(message: str):
    """Show an info toast."""
    show_toast(message, icon="ℹ")


# For testing
if __name__ == "__main__":
    print("Showing toast in 1 second...")
    time.sleep(1)
    
    show_toast("Context captured!", 2000, "📸")
    
    time.sleep(3)
    show_success("Text generated successfully!")
    
    time.sleep(3)
    print("Done")
