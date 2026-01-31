"""
Selection Context Listener

Monitors text selection to detect when user selects AI-generated text.
Triggers appropriate dialogs based on selection type.
"""

import time
import threading
from typing import Optional, Callable
from dataclasses import dataclass

# Import state types
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


@dataclass
class SelectionInfo:
    """Information about a text selection."""
    text: str
    start: int
    end: int
    is_full_ai: bool = False
    is_partial_ai: bool = False
    source_window: Optional[str] = None


class SelectionContextListener:
    """
    Monitors clipboard/selection changes and triggers appropriate dialogs.
    
    Behavior:
    - Full AI text selected → Open Intent+Tone dialog
    - Partial AI text selected → Open Improve dialog
    - User-only text → Do nothing
    """
    
    def __init__(self, state):
        """
        Initialize selection listener.
        
        Args:
            state: WritingState instance for tracking AI text ranges
        """
        self.state = state
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._last_clipboard: str = ""
        self._check_interval: float = 0.3  # Check every 300ms
        
        # Callbacks
        self._on_full_selection: Optional[Callable] = None
        self._on_partial_selection: Optional[Callable] = None
    
    def set_full_selection_callback(self, callback: Callable[[SelectionInfo], None]):
        """Set callback for when full AI text is selected."""
        self._on_full_selection = callback
    
    def set_partial_selection_callback(self, callback: Callable[[SelectionInfo], None]):
        """Set callback for when partial AI text is selected."""
        self._on_partial_selection = callback
    
    def _get_clipboard_text(self) -> Optional[str]:
        """Get current clipboard text."""
        try:
            import win32clipboard
            
            win32clipboard.OpenClipboard()
            try:
                if win32clipboard.IsClipboardFormatAvailable(win32clipboard.CF_UNICODETEXT):
                    text = win32clipboard.GetClipboardData(win32clipboard.CF_UNICODETEXT)
                    return text
            finally:
                win32clipboard.CloseClipboard()
            
            return None
            
        except ImportError:
            # Fallback to tkinter
            try:
                import tkinter as tk
                root = tk.Tk()
                root.withdraw()
                try:
                    text = root.clipboard_get()
                    return text
                except tk.TclError:
                    return None
                finally:
                    root.destroy()
            except:
                return None
        except Exception:
            return None
    
    def _get_current_selection(self) -> Optional[SelectionInfo]:
        """
        Get information about the current text selection.
        
        Note: This is a simplified implementation. Full implementation would
        need to hook into the active application to get precise selection ranges.
        """
        clipboard_text = self._get_clipboard_text()
        
        if not clipboard_text or clipboard_text == self._last_clipboard:
            return None
        
        self._last_clipboard = clipboard_text
        
        # Create selection info
        # Note: Start/end positions are approximations since we can't get
        # the exact cursor positions from clipboard alone
        selection = SelectionInfo(
            text=clipboard_text,
            start=0,
            end=len(clipboard_text)
        )
        
        # Check if selection matches AI-generated text
        if self.state.last_ai_text_range:
            ai_text_length = self.state.last_ai_text_range.length
            selection_length = len(clipboard_text)
            
            # Heuristic: If selection length matches AI text length, assume full match
            # This is simplified - a real implementation would track exact positions
            if abs(selection_length - ai_text_length) < 5:  # Allow small variance
                selection.is_full_ai = True
            elif selection_length < ai_text_length and selection_length > 10:
                # Partial selection of AI text
                selection.is_partial_ai = True
        
        return selection
    
    def _check_selection(self):
        """Check for selection changes."""
        selection = self._get_current_selection()
        
        if selection is None:
            return
        
        # Don't trigger if dialog is already visible
        if self.state.dialog_visible:
            return
        
        if selection.is_full_ai and self._on_full_selection:
            print(f"📋 Full AI text selected ({len(selection.text)} chars)")
            self._on_full_selection(selection)
            
        elif selection.is_partial_ai and self._on_partial_selection:
            print(f"✂️ Partial AI text selected ({len(selection.text)} chars)")
            self._on_partial_selection(selection)
    
    def _run_loop(self):
        """Main monitoring loop."""
        while self._running:
            try:
                self._check_selection()
            except Exception as e:
                print(f"Selection check error: {e}")
            
            time.sleep(self._check_interval)
    
    def start(self):
        """Start the selection listener."""
        if self._running:
            return
        
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
    
    def stop(self):
        """Stop the selection listener."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=1.0)
            self._thread = None
    
    def is_running(self) -> bool:
        """Check if listener is running."""
        return self._running


# For testing
if __name__ == "__main__":
    from writing_mode.state import state
    
    listener = SelectionContextListener(state)
    
    def on_full(selection):
        print(f"Full selection callback: {selection.text[:50]}...")
    
    def on_partial(selection):
        print(f"Partial selection callback: {selection.text[:50]}...")
    
    listener.set_full_selection_callback(on_full)
    listener.set_partial_selection_callback(on_partial)
    
    print("Starting selection listener. Copy some text to test...")
    listener.start()
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        listener.stop()
        print("Stopped")
